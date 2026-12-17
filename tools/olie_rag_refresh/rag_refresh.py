"""Bounded local lexical refresh of known stale RAG indexes; preserve semantic checkpoint."""
import argparse, datetime as dt, fcntl, json, math, os, re, sqlite3, sys, tempfile
from pathlib import Path
GIB=1024**3
SCOPES={"ORACLE":"ORACLE-MATRIX-GRID"}
REPOS={"ORACLE":"RetroShopPT/ORACLE-MATRIX-GRID"}
def gate(snapshot,baseline=None):
    h=snapshot.get("host",{}); metrics=h.get("compilation_gate",{}).get("metrics",{})
    s=h.get("swap_used_mib"); free=h.get("free_bytes"); load=h.get("load_1m"); cores=h.get("logical_cores")
    number=lambda x:isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x)
    return bool(snapshot.get("process_observation") is True and not snapshot.get("build_processes") and metrics.get("pressure")=="normal"
        and number(free) and free>=(25.25*GIB) and number(load) and number(cores) and cores>0 and 0<=load<cores*0.5
        and number(s) and 0<=s<6144 and (baseline is None or s<=baseline+128))
def connect_ro(path):
    if path.is_symlink() or not path.is_file():raise ValueError("Invalid local database")
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3)
def rows(db_path):
    with connect_ro(db_path) as c:
        return {r[0]:{"commit":r[1],"docs":r[2],"chunks":r[3],"vectors":r[4]} for r in c.execute("SELECT project,commit_id,docs,chunks,vectors FROM index_runs WHERE project IN (?)",tuple(SCOPES))}
def plan(existing,heads):
    return [{"project":p,"old":existing.get(p,{}).get("commit"),"head":h,"action":"current" if existing.get(p,{}).get("commit")==h else "refresh_lexical"} for p,h in heads.items() if p in SCOPES and isinstance(h,str) and re.fullmatch(r"[a-f0-9]{40}",h)]
def backup(db_path,folder):
    # A local, private backup; no raw document data exported.
    if db_path.stat().st_size>64*1024**2:raise ValueError("Index exceeds checkpoint budget")
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.is_symlink() or folder.stat().st_mode&0o077:raise ValueError("Checkpoint directory not private")
    fd,name=tempfile.mkstemp(prefix="rag-lexical-",suffix=".sqlite3",dir=folder);os.close(fd);p=Path(name)
    try:
        with connect_ro(db_path) as src,sqlite3.connect(p) as dst:
            src.backup(dst,pages=128)
            if dst.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("Checkpoint integrity failed")
        os.chmod(p,0o600);return p
    except BaseException:p.unlink(missing_ok=True);raise
def record(history,report):
    if history.is_symlink():raise ValueError("Unsafe ledger")
    with sqlite3.connect(history,timeout=3) as db:
        os.chmod(history,0o600)
        db.execute("CREATE TABLE IF NOT EXISTS cycles(project TEXT, commit_id TEXT, mode TEXT, chunk_count INTEGER, ts TEXT, PRIMARY KEY(project,commit_id,mode))")
        for r in report["results"]:
            if r["status"]=="lexical_current":
                db.execute("INSERT OR IGNORE INTO cycles VALUES(?,?,?,?,?)",(r["project"],r["commit"],"lexical",r["chunks"],report["observed_at"]))
        return db.execute("SELECT count(*) FROM cycles").fetchone()[0]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["plan","refresh"]);a=p.parse_args()
    root=Path.home()/"Developer/ORACLE-MATRIX-GRID";sys.path.insert(0,str(root))
    from orchestrator import ROOT,atomic
    from monitor import snapshot
    from host_engine import project_checkout
    from federated_rag import head
    from olie import _index_docs,DB
    if ROOT.resolve()!=root.resolve():raise ValueError("Root mismatch")
    state=root/"state";homes={p:root.parent/folder for p,folder in SCOPES.items()}
    def checked_head(project):
        path,repo=project_checkout(project,homes[project])
        if repo.casefold()!=REPOS[project].casefold():raise ValueError("Repository mapping changed")
        return head(path)
    existing=rows(DB);heads={p:checked_head(p) for p in SCOPES};tasks=plan(existing,heads)
    if a.command=="plan":print(json.dumps(tasks,indent=2));return
    initial=snapshot()
    if not gate(initial):print(json.dumps({"status":"deferred","reason":"lightweight lexical resource gate"}));return
    baseline=initial["host"]["swap_used_mib"]
    report={"schema":"olie.rag-refresh.v1","observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"results":[],"semantic_regeneration":"deferred","automatic_external_transfer":False,"training_performed":False}
    with (state/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:print(json.dumps({"status":"deferred","reason":"worker_busy"}));return
        if not gate(snapshot(),baseline):print(json.dumps({"status":"deferred","reason":"resource_gate"}));return
        # The existing lexical index path is bounded by the ORACLE document and chunk limits.
        actual=plan(rows(DB),{p:checked_head(p) for p in SCOPES})
        changes=[r for r in actual if r["action"]=="refresh_lexical"]
        if changes:
            cp=backup(DB,state/"olie"/"rag-checkpoints")
            report["checkpoint_preserved"]=True
            report["checkpoint_bytes"]=cp.stat().st_size
        else:report["checkpoint_preserved"]=False
        for r in changes:
            if not gate(snapshot(),baseline):
                report["results"].append({"project":r["project"],"status":"deferred_resource_gate"});break
            project=r["project"]
            # Worker lock is held, so invoke existing internal bounded lexical routine.
            out=_index_docs(project,homes[project],"en",False)
            current=checked_head(project)
            after=rows(DB).get(project,{})
            status="lexical_current" if out["commit"]==current==after.get("commit") and after.get("chunks")==out["chunks"] and after.get("vectors")==0 else "stale_or_unverified"
            report["results"].append({"project":project,"status":status,"commit":out["commit"],"chunks":out["chunks"],"documents":out["documents"],"semantic_vectors":out["semantic_vectors"]})
        report["indexed_current"]=sum(v.get("commit")==checked_head(p) for p,v in rows(DB).items())
        report["deduplicated_learning_events"]=record(state/"olie"/"rag-refresh-history.sqlite3",report)
        atomic(state/"olie"/"rag-refresh-report.json",json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
if __name__=="__main__":main()
