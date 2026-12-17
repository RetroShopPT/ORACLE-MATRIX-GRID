#!/usr/bin/env python3
"""Guarded operations: bounded integrity audit, generated-report recovery and read-only swarm."""
import argparse, concurrent.futures, datetime as dt, fcntl, hashlib, json, os, stat, struct, time
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
from orchestrator import ROOT, atomic
STATE=ROOT/"state"; HOME=STATE/"platform"
MAX_BYTES=512*1024
ARTIFACTS=("release-readiness.json","control-center.html","platform/platform-status.json")
PRIVATE=("plugin-learning.sqlite3","self-evolution.sqlite3","olie/memory.sqlite3","olie/retrieval-metrics.sqlite3","continuous-learning.sqlite3","coordination.sqlite3","platform/transfer-candidates.sqlite3","olie/code-metadata.sqlite3","olie/rag-metrics.sqlite3")
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
@contextmanager
def report_lock(root=STATE):
    # Shared with existing writers to prevent recovery replacing a fresh concurrent report.
    with (root/"platform-report.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield
def regular_read(root,relative,limit=MAX_BYTES):
    """No symlink following; strict bounded regular owned file within the approved root."""
    raw=Path(relative)
    if raw.is_absolute() or not raw.parts or any(x in (".","..") for x in raw.parts):raise ValueError("Invalid relative path")
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for part in raw.parts[:-1]:
            child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd);os.close(fd);fd=child
        f=os.open(raw.parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        with os.fdopen(f,"rb") as stream:
            meta=os.fstat(stream.fileno())
            if not stat.S_ISREG(meta.st_mode) or meta.st_uid!=os.getuid() or meta.st_nlink!=1 or meta.st_size>limit:raise ValueError("Unsuitable file or size")
            data=stream.read(limit+1)
            if len(data)>limit:raise ValueError("File exceeds bound")
            return data
    finally:os.close(fd)
class DashboardParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.headings=[];self.tables=0;self.external=[];self.scripts=0;self._heading=None;self._text=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("h1","h2","h3"):self._heading=tag;self._text=[]
        if tag=="table":self.tables+=1
        if tag in ("script","iframe","object","embed"):self.scripts+=1
        for key,value in attrs:
            if key in ("src","href","action") and value and not value.startswith("#"):self.external.append(key)
            if key.startswith("on"):self.scripts+=1
    def handle_data(self,data):
        if self._heading:self._text.append(data)
    def handle_endtag(self,tag):
        if tag==self._heading:self.headings.append("".join(self._text).strip());self._heading=None
def dashboard_checks(data):
    h=DashboardParser();h.feed(data.decode("utf-8"));h.close()
    required=("ORACLE Control Center","Release readiness","Universal Intelligence Platform")
    checks={"required_headings":all(x in h.headings for x in required),"table_count":h.tables>=3,"no_active_content":h.scripts==0,"no_linked_external_resources":not h.external}
    return {"passed":all(checks.values()),"checks":checks,"headings":h.headings,"table_count":h.tables,"note":"Structural HTML audit only; no visual rendering or accessibility certification"}
def validate(relative,data):
    if relative=="control-center.html":return dashboard_checks(data)["passed"]
    if relative not in ARTIFACTS:raise ValueError("Unsupported generated artefact")
    v=json.loads(data)
    if not isinstance(v,dict):return False
    if relative=="release-readiness.json":
        return v.get("protocol_sections")==37 and len(v.get("platform_engines",[]))==18 and len({x.get("name") for x in v["platform_engines"]})==18 and v.get("release_ready") is False
    return len(v.get("engines",[]))==18 and isinstance(v.get("twin"),dict)
def integrity(root=STATE):
    results=[]
    for rel in ARTIFACTS:
        try:
            data=regular_read(root,rel);ok=validate(rel,data)
            results.append({"artifact":rel,"passed":ok,"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)})
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as e:
            results.append({"artifact":rel,"passed":False,"error_type":type(e).__name__})
    return {"artifacts":results,"passed":all(r["passed"] for r in results),"note":"Snapshot content and hash, not independent product correctness or tamper-proof attestation"}
def vault(root=STATE):
    out=[]
    for rel in PRIVATE:
        try:
            p=root/rel;parent=p.parent.resolve(strict=True);m=p.lstat()
            ok=parent==p.parent and stat.S_ISREG(m.st_mode) and m.st_uid==os.getuid() and m.st_nlink==1 and not (m.st_mode&0o077)
            out.append({"file":rel,"passed":bool(ok),"mode":oct(stat.S_IMODE(m.st_mode))})
        except OSError:out.append({"file":rel,"passed":False,"mode":None})
    return {"files":out,"passed":all(x["passed"] for x in out),"credentials_read":False,"note":"Permission metadata only; no Keychain or credential storage, no file contents"}
def save_checkpoint(root,relative,checkpoint_dir):
    if relative not in ARTIFACTS:raise ValueError("Only generated ORACLE reports allowed")
    data=regular_read(root,relative)
    if not validate(relative,data):raise ValueError("Cannot checkpoint invalid report")
    digest=hashlib.sha256(data).hexdigest()
    checkpoint_dir.mkdir(parents=True,exist_ok=True,mode=0o700)
    if checkpoint_dir.resolve()!=checkpoint_dir or stat.S_IMODE(checkpoint_dir.stat().st_mode)&0o077:raise ValueError("Checkpoint directory must be canonical and private")
    # Use one atomic JSON envelope (no separate manifest race), never overwrite source or DB.
    payload={"artifact":relative,"sha256":digest,"created":now(),"content":data.decode("utf-8")}
    p=checkpoint_dir/(relative.replace("/","--")+".json")
    atomic(p,json.dumps(payload,ensure_ascii=False))
    return {"artifact":relative,"sha256":digest,"bytes":len(data),"status":"checkpoint_saved"}
def recover(root,relative,checkpoint_dir,apply=False):
    if relative not in ARTIFACTS:raise ValueError("Only generated ORACLE reports allowed")
    current=root/relative
    try:
        data=regular_read(root,relative)
        if validate(relative,data):return {"artifact":relative,"status":"healthy_no_change","changed":False}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    # Refuse symlinks and special files even when unhealthy; missing file is allowed.
    if current.parent.resolve(strict=True)!=current.parent:raise ValueError("Noncanonical target")
    try:
        m=current.lstat()
        if not stat.S_ISREG(m.st_mode) or m.st_uid!=os.getuid() or m.st_nlink!=1:raise ValueError("Unsafe target")
    except FileNotFoundError:pass
    p=relative.replace("/","--")+".json"
    packet=json.loads(regular_read(checkpoint_dir,p,2*MAX_BYTES+4096))
    age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(packet["created"])).total_seconds()
    if not 0<=age<=86400:raise ValueError("Checkpoint stale; regenerate current report")
    data=packet["content"].encode("utf-8");digest=hashlib.sha256(data).hexdigest()
    if packet["artifact"]!=relative or packet["sha256"]!=digest or len(data)>MAX_BYTES or not validate(relative,data):raise ValueError("Checkpoint integrity failed")
    if not apply:return {"artifact":relative,"status":"recoverable","changed":False,"sha256":digest}
    # Explicit, atomic recovery of derived report only. Never change source, databases or jobs.
    atomic(current,data.decode("utf-8"))
    verified=regular_read(root,relative)
    if hashlib.sha256(verified).hexdigest()!=digest or not validate(relative,verified):raise ValueError("Recovery verification failed")
    return {"artifact":relative,"status":"restored_verified","changed":True,"sha256":digest}
def check_png(data):
    if len(data)<33 or data[:8]!=b"\x89PNG\r\n\x1a\n" or data[8:16]!=b"\x00\x00\x00\x0dIHDR":raise ValueError("Unsupported PNG header")
    w,h=struct.unpack(">II",data[16:24])
    if not (1<=w<=16384 and 1<=h<=16384):raise ValueError("Dimensions outside bound")
    return {"width":w,"height":h,"pixels":w*h,"note":"Header dimensions only; no complete decoding or visual quality assessment"}
def vision(root=STATE):
    return dashboard_checks(regular_read(root,"control-center.html"))
def run_swarm(root=STATE,parallel=False,gate=None):
    """Only three allowlisted pure read checks, not arbitrary tools or parallel agents."""
    tasks={"integrity":lambda:integrity(root),"vault":lambda:vault(root),"vision":lambda:vision(root)}
    if gate is None:
        from olie import guardian
        gate=guardian(False)["allowed"]
    if parallel and not gate:return {"status":"deferred_resource_gate","executed":False,"parallel":False}
    start=time.monotonic()
    if parallel:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            result=dict(zip(tasks,pool.map(lambda f:f(),tasks.values())))
    else:result={k:f() for k,f in tasks.items()}
    return {"status":"completed","executed":True,"parallel":parallel,"elapsed_ms":round((time.monotonic()-start)*1000,2),"task_count":len(result),"all_passed":all(x["passed"] for x in result.values()),"results":result}
def guarded(action):
    from olie import guardian
    with (STATE/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        g=guardian(False)
        if not g["allowed"]:return {"status":"deferred_resource_gate","reasons":g["reasons"],"changed":False}
        with report_lock():return action()
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    for name in ("integrity","vault","vision"):sp.add_parser(name)
    x=sp.add_parser("export");x.add_argument("--drive",type=Path,required=True)
    x=sp.add_parser("swarm");x.add_argument("--parallel",action="store_true")
    x=sp.add_parser("checkpoint");x.add_argument("artifact",choices=ARTIFACTS)
    x=sp.add_parser("recover");x.add_argument("artifact",choices=ARTIFACTS);x.add_argument("--apply",action="store_true")
    v=p.parse_args(argv);cp=HOME/"checkpoints"
    if v.cmd=="integrity":out=integrity()
    elif v.cmd=="vault":out=vault()
    elif v.cmd=="vision":out=vision()
    elif v.cmd=="export":
        dest=v.drive.expanduser()
        if dest.name!="XTREME Development Orchestrator" or not dest.is_dir():raise ValueError("Dedicated Drive folder required")
        out=run_swarm();out["observed_at"]=now()
        text="# ORACLE — Platform operations\n\n"+json.dumps(out,ensure_ascii=False,indent=2)+"\n"
        atomic(HOME/"OPERATIONS.md",text);atomic(dest/"ORACLE-OPERATIONS.md",text)
    elif v.cmd=="swarm":out=guarded(lambda:run_swarm(parallel=True,gate=True)) if v.parallel else run_swarm()
    elif v.cmd=="checkpoint":out=guarded(lambda:save_checkpoint(STATE,v.artifact,cp))
    elif v.apply:out=guarded(lambda:recover(STATE,v.artifact,cp,True))
    else:out=recover(STATE,v.artifact,cp,False)
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
