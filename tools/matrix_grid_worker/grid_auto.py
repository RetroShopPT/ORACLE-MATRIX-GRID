"""MATRIX GRID M3: opt-in pull workers, authenticated heartbeat, durable auto-placement.
Only fixed, reviewed probes; no remote shell, private source, or arbitrary prompt.
"""
import argparse, contextlib, hashlib, json, math, os, platform, re, secrets, shutil, sqlite3, subprocess, sys, time
from pathlib import Path
import grid_agent as g
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from resource_policy import placement, local_policy, ROLES
KINDS={"hash_probe":"monitoring","olie_dataset_probe":"embedding","compile_probe":"build","inference_probe":"inference"}
PI_KINDS={"hash_probe"}
RETRY_SAFE={"hash_probe","olie_dataset_probe"}
LEASE=180
FRESH=40
MAX_ATTEMPTS=2
GIB=1024**3
NODE=re.compile(r"[a-z][a-z0-9-]{0,47}\Z")
def pi_hardware():
    if platform.system()!="Linux":return False
    for p in ("/proc/device-tree/model","/sys/firmware/devicetree/base/model"):
        try:
            if "raspberry pi" in Path(p).read_bytes()[:256].decode(errors="ignore").lower():return True
        except OSError:pass
    return False
def role_ok(role):
    return ROLES.get(role)==platform.system() and (role!="pi_service" or pi_hardware())
def connect(path):
    c=sqlite3.connect(path,timeout=5);c.row_factory=sqlite3.Row
    c.executescript("""CREATE TABLE IF NOT EXISTS nonces(node TEXT NOT NULL,nonce TEXT NOT NULL,ts INTEGER NOT NULL,PRIMARY KEY(node,nonce));
    CREATE TABLE IF NOT EXISTS auto_nodes(id TEXT PRIMARY KEY, ts INTEGER NOT NULL, snapshot TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS auto_jobs(id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL,
      allow_mac INTEGER NOT NULL, node TEXT, token TEXT, deadline INTEGER, attempts INTEGER NOT NULL DEFAULT 0, result TEXT, finished INTEGER);
    """);return c
def open_db(path,pi=False):
    if pi and not pi_hardware():raise g.Rejected("Pi coordinator must run on detected Raspberry Pi")
    if shutil.disk_usage(Path(path).parent).free< (1 if pi else 25)*GIB:raise g.Rejected("coordinator storage reserve")
    return connect(path)
def enqueue(c,kind,jid=None,allow_mac=False,now=None):
    if kind not in KINDS:raise g.Rejected("unsupported recipe")
    jid=jid or secrets.token_hex(16)
    if not isinstance(jid,str) or not g.ID.fullmatch(jid):raise g.Rejected("invalid request id")
    with c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT kind,allow_mac FROM auto_jobs WHERE id=?",(jid,)).fetchone()
        if row:
            if row["kind"]!=kind or row["allow_mac"]!=int(allow_mac):raise g.Rejected("idempotency conflict")
            return jid
        if c.execute("SELECT count(*) FROM auto_jobs").fetchone()[0]>=g.MAX_QUEUE:raise g.Rejected("queue full; archive manually")
        c.execute("INSERT INTO auto_jobs(id,kind,state,created,allow_mac) VALUES(?,?,'queued',?,?)",(jid,kind,int(time.time() if now is None else now),int(allow_mac)))
    return jid
def sweep(c,now):
    # Retry only bounded side-effect-free recipes. Old completion token is fenced.
    for row in c.execute("SELECT id,kind,attempts FROM auto_jobs WHERE state='leased' AND deadline<?",(now,)).fetchall():
        state="queued" if row["kind"] in RETRY_SAFE and row["attempts"]<MAX_ATTEMPTS else "quarantined"
        c.execute("UPDATE auto_jobs SET state=?,node=NULL,token=NULL,deadline=NULL WHERE id=?",(state,row["id"]))
def heartbeat(role,payload):
    if not isinstance(payload,dict) or set(payload)!={"platform","ready","kinds","power","idle_seconds","free_gib"}:raise g.Rejected("bad heartbeat")
    if payload["platform"]!=ROLES.get(role) or type(payload["ready"]) is not bool:raise g.Rejected("role/platform mismatch")
    kinds=payload["kinds"]
    if not isinstance(kinds,list) or any(not isinstance(k,str) or k not in KINDS for k in kinds) or len(kinds)!=len(set(kinds)):raise g.Rejected("invalid recipes")
    if role=="pi_service" and not set(kinds)<=PI_KINDS:raise g.Rejected("Pi service role cannot claim heavy jobs")
    for field in ("idle_seconds","free_gib"):
        v=payload[field]
        if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or v<0):raise g.Rejected("invalid resource metric")
    if payload["power"] not in ("ac","battery","unknown","not_observed"):raise g.Rejected("bad power state")
    return payload
def candidates(c,roles,now):
    busy={r[0] for r in c.execute("SELECT node FROM auto_jobs WHERE state='leased'")}
    result=[]
    for row in c.execute("SELECT * FROM auto_nodes WHERE ts>=?",(now-FRESH,)):
        node=row["id"]
        if node not in roles or node in busy:continue
        h=json.loads(row["snapshot"])
        result.append(dict(id=node,role=roles[node],platform=h["platform"],authorized=True,online=True,
            resource_ok=h["ready"],observed_at=row["ts"],capabilities=h["kinds"]+[KINDS[k] for k in h["kinds"]],
            power=h["power"],idle_seconds=h["idle_seconds"],free_gib=h["free_gib"]))
    return result
def validate_result(kind,result):
    if kind!="inference_probe":return g.check_result(kind,result)
    if not isinstance(result,dict) or set(result)!={"status","digest","elapsed_ms"}:raise g.Rejected("invalid result")
    if result["status"] not in ("ok","blocked","failed") or type(result["elapsed_ms"]) is not int or not 0<=result["elapsed_ms"]<=120000:raise g.Rejected("invalid result")
    if result["digest"]!=(hashlib.sha256(b"5").hexdigest() if result["status"]=="ok" else None):raise g.Rejected("invalid inference result")
def process(c,message,keys,roles,now=None):
    now=int(time.time() if now is None else now)
    with c:
        c.execute("BEGIN IMMEDIATE")
        node=g.verify_request(c,message,keys,now,set(roles))
        sweep(c,now)
        action,payload=message["action"],message["payload"]
        if action=="heartbeat":
            h=heartbeat(roles[node],payload)
            c.execute("INSERT INTO auto_nodes VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET ts=excluded.ts,snapshot=excluded.snapshot",(node,now,g.canonical(h).decode()))
            return {"accepted":True}
        if action=="claim":
            if payload!={}:raise g.Rejected("invalid claim")
            ns=candidates(c,roles,now)
            if not any(n["id"]==node and n["resource_ok"] for n in ns):return {"job":None}
            for row in c.execute("SELECT * FROM auto_jobs WHERE state='queued' ORDER BY created,id").fetchall():
                target=placement(KINDS[row["kind"]],ns,capability=row["kind"],allow_mobile_fallback=bool(row["allow_mac"]),now=now)
                if target["selected"]!=node:continue
                token=secrets.token_hex(16)
                c.execute("UPDATE auto_jobs SET state='leased',node=?,token=?,deadline=?,attempts=attempts+1 WHERE id=?",(node,token,now+LEASE,row["id"]))
                return {"job":{"id":row["id"],"kind":row["kind"],"token":token,"deadline":now+LEASE}}
            return {"job":None}
        if action=="finish":
            if not isinstance(payload,dict) or set(payload)!={"id","token","result"} or any(not isinstance(payload[k],str) or not g.ID.fullmatch(payload[k]) for k in ("id","token")):raise g.Rejected("invalid completion")
            row=c.execute("SELECT * FROM auto_jobs WHERE id=? AND node=? AND token=?",(payload["id"],node,payload["token"])).fetchone()
            if not row:raise g.Rejected("stale or foreign lease")
            validate_result(row["kind"],payload["result"]);wire=g.canonical(payload["result"]).decode()
            if row["state"] in ("verified","reported","failed") and row["result"]==wire:return {"accepted":True,"state":row["state"]}
            if row["state"]!="leased" or row["deadline"]<now:raise g.Rejected("lease unavailable")
            status=payload["result"]["status"]
            state=("reported" if row["kind"]=="compile_probe" else "verified") if status=="ok" else "failed"
            c.execute("UPDATE auto_jobs SET state=?,result=?,finished=? WHERE id=?",(state,wire,now,row["id"]))
            return {"accepted":True,"state":state}
        raise g.Rejected("unsupported action")
def cpu_ok():
    if os.name!="nt":
        try:return os.getloadavg()[0] < max(1,os.cpu_count() or 1)*0.6
        except OSError:return False
    # Windows kernel counters, no optional packages or privileged access.
    import ctypes
    from ctypes import wintypes
    def times():
        a,b,c=(wintypes.FILETIME() for _ in range(3))
        if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(a),ctypes.byref(b),ctypes.byref(c)):raise OSError()
        return tuple((x.dwHighDateTime<<32)+x.dwLowDateTime for x in (a,b,c))
    try:
        x=times();time.sleep(.25);y=times();total=y[1]-x[1]+y[2]-x[2]
        return total>0 and (y[0]-x[0])/total>=.4
    except OSError:return False
def local_snapshot(role,work,compiler=None,oracle_root=None):
    free=shutil.disk_usage(work).free/GIB
    p=local_policy() if role=="mac_mobile" else {"power":"not_observed","idle_seconds":None,"allowed":True}
    ram=g.available_ram()
    if role=="mac_mobile":
        # Delegate to the actual local ORACLE resource guardian, never invent free RAM.
        ram_ok=False
        if oracle_root and (oracle_root/"olie.py").is_file():
            try:
                raw=subprocess.check_output([sys.executable,"-B","-c","from olie import guardian; import json; print(json.dumps(guardian(True)['allowed']))"],cwd=oracle_root,text=True,timeout=10)
                ram_ok=json.loads(raw)==True
            except (OSError,ValueError,subprocess.SubprocessError):pass
    else:
        ram_ok=ram is not None and ram>=(128*1024**2 if role=="pi_service" else 2*GIB)
    ok=role_ok(role) and p["allowed"] and free>=(1 if role=="pi_service" else 25.1) and ram_ok and cpu_ok()
    kinds=["hash_probe"] if role=="pi_service" else ["hash_probe","olie_dataset_probe"]
    if role in ("windows_compute","linux_compute") and compiler and compiler.is_absolute() and compiler.is_file():kinds.append("compile_probe")
    if role=="windows_compute" and oracle_root and (oracle_root/"oracle_local_chat.py").is_file():kinds.append("inference_probe")
    return dict(platform=platform.system(),ready=bool(ok),kinds=kinds,power=p["power"],idle_seconds=p["idle_seconds"],free_gib=free)
def execute(kind,role,work,compiler,oracle_root):
    start=time.monotonic()
    def gate(_):return local_snapshot(role,work,compiler,oracle_root)["ready"]
    if kind not in local_snapshot(role,work,compiler,oracle_root)["kinds"]:raise g.Rejected("unapproved local recipe")
    if kind!="inference_probe":return g.run_probe(kind,work,compiler,gate)
    answer=None;status="blocked"
    if gate(work):
        try:
            p=subprocess.run([sys.executable,str(oracle_root/"oracle_local_chat.py"),"--prompt","What is 2 + 3? Answer with the number only.","--max-new-tokens","8"],cwd=oracle_root,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=100,check=False)
            lines=[s.strip() for s in p.stdout.splitlines() if s.strip()]
            status="ok" if p.returncode==0 and lines and lines[-1]=="5" else "failed"
            if status=="ok":answer=hashlib.sha256(b"5").hexdigest()
        except (OSError,subprocess.SubprocessError):status="failed"
    return dict(status=status,digest=answer,elapsed_ms=int((time.monotonic()-start)*1000))
def worker_once(address,port,ca,key,node,role,work,compiler=None,oracle_root=None,local=False,snapshot=local_snapshot,runner=execute):
    def send(action,payload):return g.send(address,port,ca,key,node,action,payload,local)
    h=snapshot(role,work,compiler,oracle_root);send("heartbeat",h)
    if not h["ready"]:return {"status":"resource_blocked"}
    job=send("claim",{})["job"]
    if job is None:return {"status":"idle"}
    if set(job)!={"id","kind","token","deadline"} or job["kind"] not in h["kinds"] or any(not isinstance(job[k],str) or not g.ID.fullmatch(job[k]) for k in ("id","token")) or type(job["deadline"]) is not int or not 0<=job["deadline"]-time.time()<=LEASE+g.SKEW:raise g.Rejected("invalid lease")
    result=runner(job["kind"],role,work,compiler,oracle_root)
    payload=dict(id=job["id"],token=job["token"],result=result)
    for i in range(3):
        try:return send("finish",payload)
        except (OSError,g.Rejected):
            if i==2:raise
            time.sleep(2)
def cli():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("enqueue","status","serve"):
        s=sub.add_parser(name);s.add_argument("--db",type=Path,required=True);s.add_argument("--pi-coordinator",action="store_true")
        if name=="enqueue":s.add_argument("--kind",choices=KINDS,required=True);s.add_argument("--id");s.add_argument("--allow-mobile-fallback",action="store_true")
        if name=="serve":
            s.add_argument("--bind",required=True);s.add_argument("--port",default=9444,type=int);s.add_argument("--cert",required=True);s.add_argument("--tls-key",required=True);s.add_argument("--node",action="append",required=True,help="alias=role=private-key-file")
    s=sub.add_parser("worker");s.add_argument("--server",required=True);s.add_argument("--port",default=9444,type=int);s.add_argument("--ca",type=Path,required=True);s.add_argument("--key",type=Path,required=True);s.add_argument("--node",required=True);s.add_argument("--role",choices=ROLES,required=True);s.add_argument("--work",type=Path,required=True);s.add_argument("--compiler",type=Path);s.add_argument("--oracle-root",type=Path);s.add_argument("--loop",action="store_true")
    a=p.parse_args()
    if a.cmd=="worker":
        if not role_ok(a.role):p.error("role not compatible with observed hardware")
        key=g.read_key(a.key)
        while True:
            try:print(json.dumps(worker_once(a.server,a.port,a.ca,key,a.node,a.role,a.work,a.compiler,a.oracle_root)),flush=True)
            except (OSError,ValueError,KeyError,sqlite3.Error):print(json.dumps({"status":"connection_or_request_failed"}),flush=True)
            if not a.loop:return
            time.sleep(5)
    elif a.cmd=="serve":
        if platform.system()=="Darwin":p.error("portable Mac cannot be the automatic coordinator")
        keys={};roles={}
        for spec in a.node:
            node,role,path=spec.split("=",2)
            if not NODE.fullmatch(node) or role not in ROLES or node in keys:raise g.Rejected("invalid enrollment")
            roles[node]=role;keys[node]=g.read_key(Path(path))
        if len(set(keys.values()))!=len(keys):raise g.Rejected("node keys must be distinct")
        with contextlib.closing(open_db(a.db,a.pi_coordinator)):pass
        with g.make_server(a.bind,a.port,a.db,keys,a.cert,a.tls_key,db_factory=lambda path:open_db(path,a.pi_coordinator),processor=lambda c,m,k:process(c,m,k,roles),allowed_nodes=set(roles)) as srv:srv.serve_forever()
    else:
        with contextlib.closing(open_db(a.db,a.pi_coordinator)) as c:
            if a.cmd=="enqueue":print(enqueue(c,a.kind,a.id,a.allow_mobile_fallback))
            else:
                with c:
                    c.execute("BEGIN IMMEDIATE");sweep(c,int(time.time()))
                print(json.dumps({"jobs":[dict(r) for r in c.execute("SELECT id,kind,state,node,attempts,created,finished FROM auto_jobs ORDER BY created")],"nodes":[dict(r) for r in c.execute("SELECT id,ts FROM auto_nodes")]},indent=2))
if __name__=="__main__":cli()
