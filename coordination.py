#!/usr/bin/env python3
"""ORACLE coordination ledger: dependencies, benchmarks, knowledge, handoffs and quality review."""
import argparse, datetime as dt, json, math, sqlite3, os
from pathlib import Path
from orchestrator import ROOT, atomic

STATE=ROOT/"state"
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def connect(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=5); os.chmod(path,0o600); db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS dependencies(project TEXT, requires TEXT, status TEXT, reference TEXT, updated TEXT, PRIMARY KEY(project,requires));
    CREATE TABLE IF NOT EXISTS benchmarks(id INTEGER PRIMARY KEY, project TEXT, metric TEXT, unit TEXT, value REAL, context TEXT, commit_id TEXT, reference TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS knowledge(id INTEGER PRIMARY KEY, project TEXT, topic TEXT, summary TEXT, reference TEXT, created TEXT);
    CREATE TABLE IF NOT EXISTS handoffs(id INTEGER PRIMARY KEY, project TEXT, sender TEXT, summary TEXT, reference TEXT, created TEXT, acknowledged_by TEXT, acknowledged_at TEXT);""")
    return db
def project(name):
    if name.casefold()=="oracle": return "ORACLE"
    conf=json.loads((ROOT/"config.json").read_text())
    matches=[s["name"] for s in conf["streams"] if s["name"].casefold()==name.casefold()]
    if len(matches)!=1: raise ValueError("Use exact project name from oracle.py projects")
    return matches[0]
def required(*values):
    if any(not x.strip() or len(x)>2000 for x in values): raise ValueError("Nonempty fields of at most 2000 characters required")
def add_dependency(db,a,b,status,ref):
    required(a,b,ref)
    if a==b or status not in ("candidate","verified"): raise ValueError("Invalid dependency")
    # Serialize graph validation and update so concurrent sessions cannot create a cycle.
    db.execute("BEGIN IMMEDIATE")
    try:
        g={}
        for r in db.execute("SELECT project,requires FROM dependencies"): g.setdefault(r[0],set()).add(r[1])
        g.setdefault(a,set()).add(b)
        stack=[b]; seen=set()
        while stack:
            n=stack.pop()
            if n==a: raise ValueError("Dependency cycle")
            if n not in seen: seen.add(n); stack.extend(g.get(n,()))
        db.execute("INSERT INTO dependencies VALUES(?,?,?,?,?) ON CONFLICT(project,requires) DO UPDATE SET status=excluded.status,reference=excluded.reference,updated=excluded.updated",(a,b,status,ref,now()))
        db.commit()
    except Exception: db.rollback(); raise
def add_benchmark(db,p,metric,unit,value,context,commit,reference):
    required(p,metric,unit,context,commit,reference)
    if not math.isfinite(value): raise ValueError("Finite measured value required")
    with db:
        return db.execute("INSERT INTO benchmarks(project,metric,unit,value,context,commit_id,reference,created) VALUES(?,?,?,?,?,?,?,?)",(p,metric,unit,value,context,commit,reference,now())).lastrowid
def compare(db,p,metric,unit,context):
    rows=[dict(r) for r in db.execute("SELECT * FROM benchmarks WHERE project=? AND metric=? AND unit=? AND context=? ORDER BY id DESC LIMIT 2",(p,metric,unit,context))]
    if len(rows)<2: return {"status":"insufficient_comparable_observations","observations":rows}
    new,old=rows; diff=new["value"]-old["value"]
    return {"status":"comparable_context_reported","previous":old,"current":new,"delta":diff,"percent_delta":(diff/old["value"]*100 if old["value"] else None),"note":"Session-reported measurement; identical context string is required but does not independently verify methodology."}
def add_note(db,table,p,topic,summary,reference):
    if table not in ("knowledge","handoffs"): raise ValueError("Invalid note category")
    required(p,topic,summary,reference)
    col="topic" if table=="knowledge" else "sender"
    with db: return db.execute(f"INSERT INTO {table}(project,{col},summary,reference,created) VALUES(?,?,?,?,?)",(p,topic,summary,reference,now())).lastrowid
def search_knowledge(db,query,p=None):
    if not query.strip(): raise ValueError("Query required")
    pattern="%"+query.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
    sql="SELECT * FROM knowledge WHERE (topic LIKE ? ESCAPE '\\' OR summary LIKE ? ESCAPE '\\')"
    args=[pattern,pattern]
    if p: sql+=" AND project=?"; args.append(p)
    return [dict(r) for r in db.execute(sql+" ORDER BY id DESC LIMIT 30",args)]
def overview(db):
    return {"dependencies":db.execute("SELECT COUNT(*) FROM dependencies").fetchone()[0],"verified_dependency_records":db.execute("SELECT COUNT(*) FROM dependencies WHERE status='verified'").fetchone()[0],"benchmarks":db.execute("SELECT COUNT(*) FROM benchmarks").fetchone()[0],"knowledge_notes":db.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0],"pending_handoffs":db.execute("SELECT COUNT(*) FROM handoffs WHERE acknowledged_at IS NULL").fetchone()[0],"attribution":"Session-reported records, not independent evidence"}
def quality(p):
    from oracle import project_policy,load
    conf=load(ROOT/"config.json"); policy=load(ROOT/"protocol.json")
    profile=project_policy(conf,policy,p)["workflow"] if p!="ORACLE" else policy["profiles"]["infrastructure"]
    rows=[]; path=STATE/"oracle.sqlite3"
    if path.is_file():
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3); db.row_factory=sqlite3.Row
        try: rows=[dict(r) for r in db.execute("SELECT status,summary,reference,attribution,created FROM evidence WHERE project=? ORDER BY id DESC LIMIT 10",(p,))]
        finally: db.close()
    return {"project":p,"required_checks":profile["checks"],"reported_evidence":rows,"status":"review_required","note":"No automatic promotion. Verify actual artifacts, results, publication and unresolved limitations."}
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__); sp=ap.add_subparsers(dest="cmd",required=True)
    sp.add_parser("status")
    x=sp.add_parser("dependency-add"); x.add_argument("project"); x.add_argument("requires"); x.add_argument("--status",choices=["candidate","verified"],required=True); x.add_argument("--reference",required=True)
    x=sp.add_parser("dependencies"); x.add_argument("--project")
    x=sp.add_parser("benchmark-add"); x.add_argument("project"); x.add_argument("--metric",required=True); x.add_argument("--unit",required=True); x.add_argument("--value",required=True,type=float); x.add_argument("--context",required=True); x.add_argument("--commit",required=True); x.add_argument("--reference",required=True)
    x=sp.add_parser("compare"); x.add_argument("project"); x.add_argument("--metric",required=True); x.add_argument("--unit",required=True); x.add_argument("--context",required=True)
    x=sp.add_parser("knowledge-add"); x.add_argument("project"); x.add_argument("--topic",required=True); x.add_argument("--summary",required=True); x.add_argument("--reference",required=True)
    x=sp.add_parser("knowledge-search"); x.add_argument("query"); x.add_argument("--project")
    x=sp.add_parser("handoff-add"); x.add_argument("project"); x.add_argument("--sender",required=True); x.add_argument("--summary",required=True); x.add_argument("--reference",required=True)
    x=sp.add_parser("inbox"); x.add_argument("project")
    x=sp.add_parser("handoff-ack"); x.add_argument("id",type=int); x.add_argument("--session",required=True)
    x=sp.add_parser("quality"); x.add_argument("project")
    a=ap.parse_args(argv)
    db=connect(STATE/"coordination.sqlite3")
    try:
        if a.cmd=="status": out=overview(db)
        elif a.cmd=="dependency-add":
            add_dependency(db,project(a.project),project(a.requires),a.status,a.reference); out={"recorded":True}
        elif a.cmd=="dependencies":
            out=[dict(r) for r in (db.execute("SELECT * FROM dependencies WHERE project=? OR requires=? ORDER BY project,requires",(project(a.project),project(a.project))) if a.project else db.execute("SELECT * FROM dependencies ORDER BY project,requires"))]
        elif a.cmd=="benchmark-add": out={"id":add_benchmark(db,project(a.project),a.metric,a.unit,a.value,a.context,a.commit,a.reference),"attribution":"session_reported"}
        elif a.cmd=="compare": out=compare(db,project(a.project),a.metric,a.unit,a.context)
        elif a.cmd=="knowledge-add": out={"id":add_note(db,"knowledge",project(a.project),a.topic,a.summary,a.reference)}
        elif a.cmd=="knowledge-search": out=search_knowledge(db,a.query,project(a.project) if a.project else None)
        elif a.cmd=="handoff-add": out={"id":add_note(db,"handoffs",project(a.project),a.sender,a.summary,a.reference),"delivery":"shared inbox; recipient must explicitly read"}
        elif a.cmd=="inbox": out=[dict(r) for r in db.execute("SELECT * FROM handoffs WHERE project=? AND acknowledged_at IS NULL ORDER BY id LIMIT 30",(project(a.project),))]
        elif a.cmd=="handoff-ack":
            required(a.session)
            with db:
                if db.execute("UPDATE handoffs SET acknowledged_by=?,acknowledged_at=? WHERE id=? AND acknowledged_at IS NULL",(a.session,now(),a.id)).rowcount!=1: raise ValueError("Unknown or already acknowledged handoff")
            out={"acknowledged":a.id}
        else: out=quality(project(a.project))
    finally: db.close()
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__": main()

