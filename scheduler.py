#!/usr/bin/env python3
"""ORACLE persistent scheduler: approved recipes, dependency gates and bounded local logs."""
import argparse, datetime as dt, fcntl, json, os, selectors, signal, sqlite3, subprocess, sys, time, shutil
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB, GIB
from monitor import snapshot
from resource_policy import local_policy

STATE=ROOT/"state"; KINDS=("self-test","refresh","swift-test","cmake-build")
HEAVY={"swift-test","cmake-build"}; LOG_CAP=1024**2
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5); db.row_factory=sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL, priority INTEGER NOT NULL, automatic INTEGER NOT NULL, params TEXT NOT NULL, deps TEXT NOT NULL, status TEXT NOT NULL, started TEXT, finished TEXT, note TEXT)""")
    return db
def enqueue(db,kind,priority=5,automatic=False,params=None,deps=()):
    if kind not in KINDS or not 1<=priority<=9: raise ValueError("Invalid recipe or priority 1..9")
    if automatic and kind!="self-test": raise ValueError("Only self-test may run unattended")
    if len(set(deps))!=len(deps): raise ValueError("Repeated dependency")
    for x in deps:
        if not db.execute("SELECT id FROM jobs WHERE id=?",(x,)).fetchone(): raise ValueError("Unknown job dependency")
    if db.execute("SELECT id FROM jobs WHERE kind=? AND params=? AND status IN ('queued','running')",(kind,json.dumps(params or {},sort_keys=True))).fetchone(): raise ValueError("Equivalent job already queued or running")
    with db:
        return db.execute("INSERT INTO jobs(created,kind,priority,automatic,params,deps,status) VALUES(?,?,?,?,?,?,'queued')",(now(),kind,priority,int(automatic),json.dumps(params or {},sort_keys=True),json.dumps(list(deps)))).lastrowid
def eligible(db,auto=False,allow_heavy=False):
    for row in db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY priority,id"):
        if auto and not row["automatic"]: continue
        if row["kind"] in HEAVY and not allow_heavy: continue
        deps=json.loads(row["deps"])
        if any(db.execute("SELECT status FROM jobs WHERE id=?",(x,)).fetchone()[0]!="succeeded" for x in deps): continue
        return dict(row)
    return None
def job_list(db):
    return [dict(r) for r in db.execute("SELECT id,kind,priority,automatic,status,created,started,finished,note,deps FROM jobs ORDER BY id DESC LIMIT 100")]
def lease_ok(state,repo,session,exclusive=False):
    path=state/"oracle.sqlite3"
    if not path.is_file(): return False
    try:
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
        try:
            rows=db.execute("SELECT repo,session FROM leases").fetchall()
            return any(r[0].casefold()==repo.casefold() and r[1]==session for r in rows) and (not exclusive or len(rows)==1)
        finally: db.close()
    except sqlite3.Error: return False
def verified_params(project,checkout,session,kind=None):
    from host_engine import project_checkout,git_summary
    root,repo=project_checkout(project,checkout)
    g=git_summary(root)
    if g["tracked_changed_entries"] or g["branch"]=="HEAD": raise ValueError("Build adapter requires clean tracked checkout on a branch")
    if not lease_ok(STATE,repo,session): raise ValueError("Session must own repository reservation")
    p={"project":project,"checkout":str(root),"repo":repo,"session":session,"commit":g["commit"],"branch":g["branch"]}
    if kind is not None:
        from forge_intelligence import build_context,approval_fingerprint
        p["build_fingerprint"]=approval_fingerprint(p,build_context(root,kind))
    return p
def commands(job,state=STATE):
    kind=job["kind"]; p=json.loads(job["params"])
    if kind=="self-test": return ROOT,[[sys.executable,"-m","unittest","-q"]],60
    if kind=="refresh": return ROOT,[[sys.executable,str(ROOT/"orchestrator.py")],[sys.executable,str(ROOT/"plan.py")]],180
    h=snapshot()
    g=h["host"]["compilation_gate"]
    if g["status"]!="eligible_for_review": raise ValueError("Compilation blocked: "+"; ".join(g["reasons"]))
    if not lease_ok(state,p["repo"],p["session"],exclusive=True): raise ValueError("Exclusive project reservation required")
    current=verified_params(p["project"],p["checkout"],p["session"],kind)
    if any(current[k]!=p[k] for k in ("commit","branch","repo","checkout")): raise ValueError("Checkout changed after queue approval")
    from forge_intelligence import assert_approval
    assert_approval(p,current)
    root=Path(p["checkout"])
    if kind=="swift-test":
        package=root/"Package.swift"
        if not package.is_file() or package.is_symlink(): raise ValueError("No canonical Swift package")
        return root,[["/usr/bin/swift","test","--jobs","1"]],900
    if kind=="cmake-build":
        build=root/"build"; cache=build/"CMakeCache.txt"
        if build.resolve()!=build or not cache.is_file() or cache.is_symlink() or cache.stat().st_size>1024*1024: raise ValueError("Existing canonical build/CMakeCache.txt required")
        if f"CMAKE_HOME_DIRECTORY:INTERNAL={root}" not in cache.read_text().splitlines(): raise ValueError("CMake cache source mismatch")
        return root,[["cmake","--build",str(build),"--parallel","1"]],900
    raise ValueError("Unsupported recipe")
def disk_floor_ok(cwd,floor):
    try:return min(shutil.disk_usage(cwd).free,shutil.disk_usage(Path.home()).free)>=floor*GIB
    except OSError:return False
def bounded_run(args,cwd,log,timeout,cap=LOG_CAP,disk_floor=None,resource_check=None):
    if disk_floor is not None and not disk_floor_ok(cwd,disk_floor):
        return {"exit_code":125,"log_truncated":False,"log_bytes":0,"disk_floor_reached":True,"started":False}
    if resource_check is not None and not resource_check():
        return {"exit_code":126,"resource_gate_reached":True,"started":False,"log_bytes":0,"log_truncated":False}
    deadline=time.monotonic()+timeout
    proc=subprocess.Popen(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
    sel=selectors.DefaultSelector(); sel.register(proc.stdout,selectors.EVENT_READ)
    written=0; truncated=False; timed_out=False; disk_blocked=False; resource_blocked=False; next_check=0
    try:
        with log.open("wb") as out:
            while sel.get_map() or proc.poll() is None:
                if disk_floor is not None and not disk_floor_ok(cwd,disk_floor):disk_blocked=True;break
                if resource_check is not None and time.monotonic()>=next_check:
                    if not resource_check():resource_blocked=True;break
                    next_check=time.monotonic()+2
                remaining=deadline-time.monotonic()
                if remaining<=0: timed_out=True; break
                if not sel.get_map():
                    time.sleep(min(remaining,0.5));continue
                for key,_ in sel.select(min(remaining,0.5)):
                    chunk=os.read(key.fd,65536)
                    if not chunk: sel.unregister(key.fileobj); continue
                    if written<cap:
                        take=chunk[:cap-written]; out.write(take); written+=len(take)
                        if len(take)<len(chunk): truncated=True
                    else: truncated=True
                if proc.poll() is not None and not sel.get_map(): break
            if timed_out or disk_blocked or resource_blocked:
                try: os.killpg(proc.pid,signal.SIGTERM)
                except ProcessLookupError: pass
                try: proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try: os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait()
            else:
                try: proc.wait(timeout=max(0.1,deadline-time.monotonic()))
                except subprocess.TimeoutExpired:
                    timed_out=True
                    try: os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError: pass
                    proc.wait()
        return {"exit_code":125 if disk_blocked else 126 if resource_blocked else 124 if timed_out else proc.returncode,"log_truncated":truncated,"log_bytes":written,"disk_floor_reached":disk_blocked,"resource_gate_reached":resource_blocked}
    finally: sel.close(); proc.stdout.close()
def run_next(auto=False,allow_heavy=False,state=STATE):
    state.mkdir(exist_ok=True)
    with (state/"worker.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return {"status":"deferred","reason":"ORACLE worker active"}
        db=connect(state/"scheduler.sqlite3")
        try:
            if db.execute("SELECT id FROM jobs WHERE status='running'").fetchone(): return {"status":"deferred","reason":"Interrupted/running job requires review"}
            job=eligible(db,auto,allow_heavy)
            if not job: return {"status":"idle"}
            guarded=auto or job["kind"] in HEAVY
            if guarded:
                mobile=local_policy()
                if not mobile["allowed"]: return {"status":"deferred","job":job["id"],"reason":"; ".join(mobile["reasons"])}
            try: cwd,steps,timeout=commands(job,state)
            except ValueError as e: return {"status":"deferred","job":job["id"],"reason":str(e)}
            with db: db.execute("UPDATE jobs SET status='running',started=? WHERE id=?",(now(),job["id"]))
            out=[]; status="failed"
            try:
                for i,args in enumerate(steps,1):
                    log=state/f"job-{job['id']}-{i}.log"
                    guard=(lambda: local_policy()["allowed"]) if guarded else None; floor=MIN_FREE_GIB if guarded else None
                    if job["kind"] in HEAVY:
                        from build_guard import runtime_ok, HEADROOM_GIB
                        fresh=snapshot()["host"]["compilation_gate"]
                        if fresh["status"]!="eligible_for_review":
                            out.append({"exit_code":126,"started":False,"reasons":fresh["reasons"]}); break
                        baseline=fresh["metrics"]["swap_mib"]
                        guard=lambda: local_policy()["allowed"] and runtime_ok(baseline)
                        floor=MIN_FREE_GIB+HEADROOM_GIB
                    r=bounded_run(args,cwd,log,timeout,disk_floor=floor,resource_check=guard); out.append(r)
                    if r["exit_code"]!=0: break
                else: status="succeeded"
            except (OSError,subprocess.SubprocessError) as e:
                out.append({"error":type(e).__name__})
            finally:
                with db: db.execute("UPDATE jobs SET status=?,finished=?,note=? WHERE id=?",(status,now(),json.dumps(out),job["id"]))
            return {"job":job["id"],"kind":job["kind"],"status":status,"steps":out,"note":"Exit status only; not full product validation"}
        finally: db.close()
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__); sp=p.add_subparsers(dest="cmd",required=True)
    sp.add_parser("list")
    x=sp.add_parser("enqueue"); x.add_argument("kind",choices=KINDS); x.add_argument("--priority",type=int,default=5); x.add_argument("--auto",action="store_true"); x.add_argument("--depends",type=int,action="append",default=[]); x.add_argument("--project"); x.add_argument("--checkout"); x.add_argument("--session")
    x=sp.add_parser("run-next"); x.add_argument("--auto",action="store_true"); x.add_argument("--allow-heavy",action="store_true")
    x=sp.add_parser("cancel"); x.add_argument("id",type=int)
    a=p.parse_args(argv)
    if a.cmd=="run-next": result=run_next(a.auto,a.allow_heavy)
    else:
        db=connect(STATE/"scheduler.sqlite3")
        try:
            if a.cmd=="list": result=job_list(db)
            elif a.cmd=="enqueue":
                params={}
                if a.kind in HEAVY:
                    if not all((a.project,a.checkout,a.session)): raise ValueError("Explicit project, exact checkout and reservation session required")
                    params=verified_params(a.project,a.checkout,a.session,a.kind)
                result={"job":enqueue(db,a.kind,a.priority,a.auto,params,a.depends),"status":"queued"}
            else:
                with db:
                    cur=db.execute("UPDATE jobs SET status='cancelled',finished=? WHERE id=? AND status='queued'",(now(),a.id))
                    if cur.rowcount!=1: raise ValueError("Only queued jobs may be cancelled")
                result={"cancelled":a.id}
        finally: db.close()
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__": main()

