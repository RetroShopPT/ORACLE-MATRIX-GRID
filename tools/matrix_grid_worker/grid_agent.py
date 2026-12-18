#!/usr/bin/env python3
"""MATRIX GRID M2 experimental: bounded, mutually application-authenticated
synthetic jobs over certificate-verified HTTPS. No arbitrary commands or code."""
import argparse
import ctypes
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import secrets
import shutil
import sqlite3
import ssl
import subprocess
import tempfile
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

NODES = {"windows-01", "windows-02", "linux-01"}
KINDS = {"hash_probe", "compile_probe", "olie_dataset_probe"}
GIB = 1024**3
MAX_BODY = 8192
MAX_QUEUE = 256
SKEW = 90
LEASE = 120
HEX = re.compile(r"[0-9a-f]{64}\Z")
ID = re.compile(r"[0-9a-f]{32}\Z")
SOURCE = b"int grid_probe(int x) { return x * 2 + 1; }\n"

class Rejected(ValueError): pass

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def unique(pairs):
    d = {}
    for k, v in pairs:
        if k in d: raise Rejected("duplicate key")
        d[k] = v
    return d

def decode(raw):
    if len(raw) > MAX_BODY: raise Rejected("oversize body")
    return json.loads(raw, object_pairs_hook=unique)

def endpoint(address, local=False):
    a = ipaddress.ip_address(address)
    if a.version != 4 or (a not in ipaddress.ip_network("100.64.0.0/10") and not (local and a.is_loopback)):
        raise Rejected("only explicit Tailscale IPv4 or explicit loopback test")
    return str(a)

def read_key(path):
    if os.name != "nt" and path.stat().st_mode & 0o077:
        raise Rejected("key file must not be group/world accessible")
    with path.open("rb") as f: value = f.read(130).strip()
    if not HEX.fullmatch(value.decode("ascii")): raise Rejected("expected 32-byte hex key")
    return bytes.fromhex(value.decode())

def sign(key, body):
    return hmac.new(key, canonical(body), hashlib.sha256).hexdigest()

def packet(key, node, action, payload, now=None):
    body = {"node":node,"action":action,"payload":payload,"nonce":secrets.token_hex(16),
            "timestamp":int(time.time() if now is None else now)}
    return {**body,"signature":sign(key,body)}

def open_db(path):
    path = Path(path)
    if shutil.disk_usage(path.parent).free <= 25*GIB:
        raise Rejected("coordinator storage reserve reached")
    return connect(path)

def connect(path):
    c = sqlite3.connect(path, timeout=3)
    c.execute("PRAGMA journal_mode=DELETE")
    c.executescript("""CREATE TABLE IF NOT EXISTS jobs(
      id TEXT PRIMARY KEY,node TEXT NOT NULL,kind TEXT NOT NULL,state TEXT NOT NULL,
      deadline INTEGER,result TEXT,created INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS nonces(node TEXT NOT NULL,nonce TEXT NOT NULL,ts INTEGER NOT NULL,
      PRIMARY KEY(node,nonce));""")
    return c

def enqueue(c, node, kind, now=None):
    if node not in NODES or kind not in KINDS: raise Rejected("unknown node or task")
    with c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] >= MAX_QUEUE:
            raise Rejected("queue full; operator archival required")
        jid=secrets.token_hex(16)
        c.execute("INSERT INTO jobs VALUES (?,?,?,'queued',NULL,NULL,?)",
                  (jid,node,kind,int(time.time() if now is None else now)))
    return jid

def verify_request(c, message, keys, now, allowed_nodes=NODES):
    if not isinstance(message,dict) or set(message)!={"node","action","payload","nonce","timestamp","signature"}:
        raise Rejected("invalid request")
    node=message["node"]
    if not isinstance(node,str) or node not in keys or node not in allowed_nodes:
        raise Rejected("unauthorized node")
    if type(message["timestamp"]) is not int or abs(now-message["timestamp"])>SKEW:
        raise Rejected("expired clock window")
    if not isinstance(message["nonce"],str) or not ID.fullmatch(message["nonce"]): raise Rejected("invalid nonce")
    sig=message["signature"]
    if not isinstance(sig,str) or not HEX.fullmatch(sig): raise Rejected("invalid signature")
    body={k:v for k,v in message.items() if k!="signature"}
    if not hmac.compare_digest(sig,sign(keys[node],body)): raise Rejected("authentication failed")
    c.execute("DELETE FROM nonces WHERE ts < ?",(now-SKEW*2-1,))
    if c.execute("SELECT COUNT(*) FROM nonces").fetchone()[0]>=4096: raise Rejected("nonce capacity")
    try: c.execute("INSERT INTO nonces VALUES (?,?,?)",(node,message["nonce"],message["timestamp"]))
    except sqlite3.IntegrityError as e: raise Rejected("replayed request") from e
    return node

def expected(kind):
    if kind=="hash_probe": return hashlib.sha256(b"ORACLE MATRIX GRID synthetic v1").hexdigest()
    if kind=="olie_dataset_probe":
        data=[{"input":"1+1","output":"2"},{"input":"2+2","output":"4"},{"input":"1+1","output":"2"}]
        rows=sorted({canonical(x) for x in data})
        return hashlib.sha256(b"\n".join(rows)).hexdigest()
    return None

def check_result(kind, result):
    if not isinstance(result,dict) or set(result)!={"status","digest","elapsed_ms"}: raise Rejected("invalid result")
    if result["status"] not in {"ok","blocked","failed"}: raise Rejected("invalid status")
    if type(result["elapsed_ms"]) is not int or not 0<=result["elapsed_ms"]<=120000: raise Rejected("invalid duration")
    digest=result["digest"]
    if result["status"]=="ok":
        if not isinstance(digest,str) or not HEX.fullmatch(digest): raise Rejected("invalid digest")
        known=expected(kind)
        if known is not None and not hmac.compare_digest(known,digest): raise Rejected("incorrect deterministic result")
    elif digest is not None: raise Rejected("unexpected digest")

def process(c, message, keys, now=None):
    now=int(time.time() if now is None else now)
    with c:
        c.execute("BEGIN IMMEDIATE")
        node=verify_request(c,message,keys,now)
        # Expired leases are quarantined. No automatic replay/re-execution.
        c.execute("UPDATE jobs SET state='expired' WHERE state='leased' AND deadline < ?",(now,))
        action,payload=message["action"],message["payload"]
        if action=="claim":
            if payload!={}: raise Rejected("invalid claim")
            if c.execute("SELECT 1 FROM jobs WHERE node=? AND state='leased'",(node,)).fetchone():
                return {"job":None}
            row=c.execute("SELECT id,kind FROM jobs WHERE node=? AND state='queued' ORDER BY created,id LIMIT 1",(node,)).fetchone()
            if row is None: return {"job":None}
            c.execute("UPDATE jobs SET state='leased',deadline=? WHERE id=?",(now+LEASE,row[0]))
            return {"job":{"id":row[0],"kind":row[1],"deadline":now+LEASE}}
        if action=="finish":
            if not isinstance(payload,dict) or set(payload)!={"id","result"} or not isinstance(payload["id"],str) or not ID.fullmatch(payload["id"]):
                raise Rejected("invalid completion")
            row=c.execute("SELECT kind,state,deadline FROM jobs WHERE id=? AND node=?",(payload["id"],node)).fetchone()
            if not row or row[1]!="leased" or row[2]<now: raise Rejected("job not leased")
            check_result(row[0],payload["result"])
            state="reported"
            if payload["result"]["status"]=="ok" and expected(row[0]) is not None: state="digest_verified"
            c.execute("UPDATE jobs SET state=?,result=? WHERE id=?",(state,canonical(payload["result"]).decode(),payload["id"]))
            return {"accepted":True,"state":state}
        raise Rejected("unsupported action")

def available_ram():
    if os.name=="nt":
        class Memory(ctypes.Structure):
            _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(k,ctypes.c_ulonglong) for k in ("total","available","page_total","page_avail","virtual_total","virtual_avail","extended")]
        m=Memory();m.length=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): return m.available
    elif os.path.isfile("/proc/meminfo"):
        try:
            with open("/proc/meminfo",encoding="ascii") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):return int(line.split()[1])*1024
        except OSError: pass
    return None

def resource_ok(work):
    ram=available_ram()
    return shutil.disk_usage(work).free > 25*GIB + 32*1024**2 and ram is not None and ram >= 2*GIB

def run_probe(kind, work, compiler=None, gate=resource_ok):
    start=time.monotonic()
    def result(status,digest=None):
        return {"status":status,"digest":digest,"elapsed_ms":int((time.monotonic()-start)*1000)}
    if kind not in KINDS: raise Rejected("unreviewed job")
    if not gate(work): return result("blocked")
    if kind!="compile_probe": return result("ok",expected(kind))
    if compiler is None: return result("blocked")
    compiler=Path(compiler)
    # Locally approved absolute compiler only. No path, source, flags or recipe received from network.
    if not compiler.is_absolute() or not compiler.is_file(): return result("blocked")
    name=compiler.name.lower()
    if name not in {"cl.exe","clang.exe","gcc.exe","clang","gcc","cc"}:return result("blocked")
    with tempfile.TemporaryDirectory(prefix="grid-",dir=work) as folder:
        root=Path(folder);source=root/"probe.c";obj=root/"probe.obj"
        source.write_bytes(SOURCE)
        args=[str(compiler),"/nologo","/c",str(source),"/Fo"+str(obj)] if name=="cl.exe" else [str(compiler),"-c",str(source),"-o",str(obj)]
        try:
            p=subprocess.run(args,cwd=root,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20,check=False,shell=False)
            if p.returncode!=0 or not obj.is_file() or obj.stat().st_size>1024*1024:return result("failed")
            return result("ok",hashlib.sha256(obj.read_bytes()).hexdigest())
        except (OSError,subprocess.TimeoutExpired):return result("failed")

def make_server(address, port, db, keys, cert, tls_key, local=False, db_factory=open_db, processor=process, allowed_nodes=NODES):
    if not keys or not set(keys)<=allowed_nodes: raise Rejected("explicit node keys required")
    address=endpoint(address,local)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            self.request.settimeout(8);super().setup()
        def do_POST(self):
            try:
                if self.path!="/v1/job" or self.headers.get("Transfer-Encoding") is not None:raise Rejected("invalid route")
                lengths=self.headers.get_all("Content-Length",[])
                if len(lengths)!=1:raise Rejected("invalid length")
                size=int(lengths[0])
                if not 0<size<=MAX_BODY:raise Rejected("body too large")
                raw=self.rfile.read(size)
                if len(raw)!=size:raise Rejected("incomplete body")
                c=db_factory(db)
                try: answer=processor(c,decode(raw),keys)
                finally:c.close()
                code=200
            except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):answer={"error":"request rejected"};code=400
            out=canonical(answer);self.send_response(code);self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(out)));self.end_headers();self.wfile.write(out)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert,tls_key)
    class BoundedTLS(HTTPServer):
        def get_request(self):
            raw,peer=super().get_request()
            try:
                raw.settimeout(8)
                return ctx.wrap_socket(raw,server_side=True),peer
            except Exception:
                raw.close()
                raise
    return BoundedTLS((address,port),Handler)

def send(address,port,ca,key,node,action,payload,local=False):
    address=endpoint(address,local)
    ctx=ssl.create_default_context(cafile=str(ca));ctx.minimum_version=ssl.TLSVersion.TLSv1_2
    conn=http.client.HTTPSConnection(address,port,context=ctx,timeout=12)
    try:
        conn.request("POST","/v1/job",body=canonical(packet(key,node,action,payload)),
                     headers={"Content-Type":"application/json"})
        response=conn.getresponse();data=response.read(MAX_BODY+1)
        if response.status!=200:raise Rejected("server rejected request")
        return decode(data)
    finally:conn.close()

def worker_once(address,port,ca,key,node,work,compiler=None,local=False,gate=resource_ok):
    if not gate(work):return {"status":"resource_blocked"}
    answer=send(address,port,ca,key,node,"claim",{},local)
    if not isinstance(answer,dict) or set(answer)!={"job"}:raise Rejected("invalid response")
    job=answer["job"]
    if job is None:return {"status":"idle"}
    if not isinstance(job,dict) or set(job)!={"id","kind","deadline"} or not isinstance(job["id"],str) or not ID.fullmatch(job["id"]):
        raise Rejected("invalid job")
    if job["kind"] not in KINDS or type(job["deadline"]) is not int or not int(time.time())<=job["deadline"]<=int(time.time())+LEASE+SKEW:
        raise Rejected("invalid lease")
    result=run_probe(job["kind"],work,compiler,gate)
    return send(address,port,ca,key,node,"finish",{"id":job["id"],"result":result},local)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("enqueue","status","serve"):
        s=sub.add_parser(name);s.add_argument("--db",type=Path,required=True)
        if name=="enqueue":s.add_argument("--node",choices=sorted(NODES),required=True);s.add_argument("--kind",choices=sorted(KINDS),required=True)
        if name=="serve":
            s.add_argument("--bind",required=True);s.add_argument("--port",type=int,default=9443);s.add_argument("--cert",required=True);s.add_argument("--tls-key",required=True);s.add_argument("--node-key",action="append",required=True,help="alias=path")
    s=sub.add_parser("worker");s.add_argument("--server",required=True);s.add_argument("--port",type=int,default=9443);s.add_argument("--ca",type=Path,required=True);s.add_argument("--node",choices=sorted(NODES),required=True);s.add_argument("--key",type=Path,required=True);s.add_argument("--work",type=Path,required=True);s.add_argument("--compiler",type=Path)
    a=p.parse_args()
    try:
        if a.cmd=="worker":
            print(json.dumps(worker_once(a.server,a.port,a.ca,read_key(a.key),a.node,a.work,a.compiler)));return
        if a.cmd=="serve":
            keys={}
            for item in a.node_key:
                node,path=item.split("=",1)
                if node in keys:raise Rejected("duplicate node")
                keys[node]=read_key(Path(path))
            if len(set(keys.values()))!=len(keys):raise Rejected("node keys must be distinct")
            c=open_db(a.db);c.close()
            with make_server(a.bind,a.port,a.db,keys,a.cert,a.tls_key) as srv:srv.serve_forever()
            return
        c=open_db(a.db)
        try:
            if a.cmd=="enqueue":print(enqueue(c,a.node,a.kind))
            else:print(json.dumps(c.execute("SELECT id,node,kind,state,result FROM jobs ORDER BY created").fetchall(),indent=2))
        finally:c.close()
    except (ValueError,OSError,sqlite3.Error) as e:p.exit(2,f"Blocked: {e}\n")
if __name__=="__main__":main()
