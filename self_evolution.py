"""Bounded self-evolution: learn a local analysis strategy, never rewrite code."""
from contextlib import closing
import argparse, ast, datetime as dt, fcntl, json, os, re, sqlite3, stat, statistics, subprocess, time
from pathlib import Path
from orchestrator import ROOT, atomic, GIB, MIN_FREE_GIB
from monitor import snapshot
from scheduler import disk_floor_ok

STATE=ROOT/"state"
FILES=("oracle.py","scheduler.py","learning_engine.py","self_evolution.py","hybrid_bridge.py","plugin_learning.py","training_engine.py")
MAX_BLOB=65536
MAX_DB=2*1024*1024
STRATEGIES=("walk","stack")

def git(root,*args):
    return subprocess.run(["git","-C",str(root),*args],check=True,capture_output=True,timeout=5).stdout

def source_trees(root,commit):
    trees=[]
    for name in FILES:
        ref=commit+":"+name
        size=int(git(root,"cat-file","-s",ref))
        if not 0<size<=MAX_BLOB or git(root,"cat-file","-t",ref).strip()!=b"blob":
            raise ValueError("Unexpected source blob")
        src=git(root,"cat-file","blob",ref)
        if len(src)!=size:raise ValueError("Blob size mismatch")
        trees.append(ast.parse(src,filename=name))
    return trees

def signature(trees,strategy):
    if strategy not in STRATEGIES:raise ValueError("Unknown strategy")
    def stack(tree):
        pending=[tree]
        while pending:
            node=pending.pop()
            yield node
            pending.extend(ast.iter_child_nodes(node))
    traversal=ast.walk if strategy=="walk" else stack
    return [sorted((type(n).__name__,getattr(n,"lineno",0),getattr(n,"col_offset",0))
                   for n in traversal(t)) for t in trees]

def experiment(trees,previous):
    expected=signature(trees,"walk")
    timings={s:[] for s in STRATEGIES}
    valid=True
    for i in range(7):
        for s in (STRATEGIES if i%2==0 else STRATEGIES[::-1]):
            start=time.perf_counter_ns()
            actual=signature(trees,s)
            timings[s].append(time.perf_counter_ns()-start)
            valid=valid and actual==expected
    medians={s:statistics.median(v) for s,v in timings.items()}
    active="walk" if previous not in STRATEGIES else previous
    other=next(s for s in STRATEGIES if s!=active)
    selected=other if medians[other]<0.9*medians[active] else active
    # Independent reference traversal and simple known fixture.
    fixture=[ast.parse("def f():\n    return 1\n")]
    audit=valid and signature(fixture,"walk")==signature(fixture,"stack") and len(signature(fixture,"walk")[0])==5
    if not audit:selected="walk"
    analyzed=signature(trees,selected)
    return {"selected":selected,"previous":active,"audit_passed":audit,
            "rollback":not audit and active!="walk","samples_per_strategy":7,
            "median_ns":medians,"nodes":sum(map(len,analyzed)),
            "files":len(trees),"change":selected!=active}

def private_db(path):
    if path.exists() or path.is_symlink():
        m=path.lstat()
        if not stat.S_ISREG(m.st_mode) or m.st_uid!=os.getuid() or m.st_nlink!=1 or m.st_mode&0o077:
            raise ValueError("Unsafe evolution database")
        if m.st_size>MAX_DB:raise ValueError("Evolution database size limit")
    else:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    db=sqlite3.connect(path,timeout=2)
    db.execute("PRAGMA max_page_count=512")
    db.execute("CREATE TABLE IF NOT EXISTS cycles(id INTEGER PRIMARY KEY, bucket INTEGER, commit_id TEXT, result TEXT, UNIQUE(bucket,commit_id))")
    return db

def last(db):
    row=db.execute("SELECT result FROM cycles ORDER BY id DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None

def write_report(state,result):
    atomic(state/"SELF-EVOLUTION.md","# ORACLE Self-Evolution Engine\n\n"+json.dumps(result,indent=2)+"\n")

def observe_jobs(state):
    p=state/"scheduler.sqlite3"
    if not p.is_file():return []
    db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
    try:
        return [{"recipe":r[0],"observations":r[1],"succeeded":r[2]} for r in db.execute(
            "SELECT kind,count(*),sum(status='succeeded') FROM (SELECT kind,status FROM jobs WHERE status IN ('succeeded','failed') ORDER BY id DESC LIMIT 100) GROUP BY kind ORDER BY kind")]
    finally:db.close()

def unoccupied(state):
    p=state/"oracle.sqlite3"
    if not p.is_file():return False
    db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
    try:return db.execute("SELECT count(*) FROM leases").fetchone()[0]==0
    finally:db.close()

def run_cycle(root=ROOT,state=STATE,auto=False):
    if (state/"self-evolution.paused").exists():return {"status":"paused"}
    if not disk_floor_ok(root,MIN_FREE_GIB+0.02):return {"status":"deferred","reason":"disk reserve"}
    h=snapshot()
    if h["host"]["gate"]["heavy_builds"]=="blocked" or not unoccupied(state):
        return {"status":"deferred","reason":"resource gate or active reservation"}
    with (state/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"deferred","reason":"worker active"}
        commit=git(root,"rev-parse","HEAD").decode().strip()
        if not re.fullmatch(r"[a-f0-9]{40,64}",commit) or git(root,"status","--porcelain"):
            return {"status":"deferred","reason":"dirty checkout"}
        bucket=int(time.time())//3600
        with closing(private_db(state/"self-evolution.sqlite3")) as db:
            prior=last(db)
            row=db.execute("SELECT result FROM cycles WHERE bucket=? AND commit_id=?",(bucket,commit)).fetchone()
            if row:
                # Restore generated report from a persisted result, no source modification.
                result=json.loads(row[0]);write_report(state,result)
                return {"status":"already_observed","result":result}
            trees=source_trees(root,commit)
            result=experiment(trees,prior["selected"] if prior else "walk")
            jobs=observe_jobs(state)
            result.update({"status":"validated_observation" if result["audit_passed"] else "failed_audit",
                "commit":commit,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),
                "free_gib":h["host"]["free_gib"],"automatic":auto,"job_history":jobs,
                "review_candidates":[r["recipe"] for r in jobs if r["succeeded"]<r["observations"]],
                "source_changes":False,"model_training":False,"network":False})
            if not disk_floor_ok(root,MIN_FREE_GIB+0.02) or not unoccupied(state):
                return {"status":"deferred","reason":"resource or reservation changed"}
            db.execute("INSERT INTO cycles(bucket,commit_id,result) VALUES(?,?,?)",(bucket,commit,json.dumps(result)))
            db.execute("DELETE FROM cycles WHERE id NOT IN (SELECT id FROM cycles ORDER BY id DESC LIMIT 96)")
            db.commit()
            write_report(state,result)
            return result

def status(state=STATE):
    path=state/"self-evolution.sqlite3"
    if not path.is_file():return {"status":"not_observed"}
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
    try:return {"paused":(state/"self-evolution.paused").exists(),"cycles":db.execute("SELECT count(*) FROM cycles").fetchone()[0],"latest":last(db)}
    finally:db.close()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("run");sub.add_parser("status");sub.add_parser("pause");sub.add_parser("resume")
    x=sub.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv)
    if a.cmd=="pause":
        atomic(STATE/"self-evolution.paused","paused\n");print("paused");return
    if a.cmd=="resume":
        (STATE/"self-evolution.paused").unlink(missing_ok=True);print("resumed");return
    result=run_cycle() if a.cmd=="run" else status()
    if a.cmd=="export":
        dest=a.drive.expanduser()
        if dest.name!="XTREME Development Orchestrator" or not dest.is_dir():raise ValueError("Dedicated Drive folder required")
        if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
        atomic(dest/"SELF-EVOLUTION.md","# ORACLE Self-Evolution Engine\n\n"+json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
