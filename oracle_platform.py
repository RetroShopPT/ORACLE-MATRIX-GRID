#!/usr/bin/env python3
"""Read-only central platform snapshots, planning, audit and bounded learning proposals."""
import argparse, datetime as dt, json, os, re, sqlite3, statistics, subprocess
from pathlib import Path
from orchestrator import ROOT, atomic
STATE=ROOT/"state"; REG=ROOT/"platform_registry.json"; HOME=STATE/"platform"
def registry():return json.loads(REG.read_text())
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def read_json(path,default):
    try:return json.loads(path.read_text())
    except (OSError,ValueError):return default
def rows(path,sql,args=()):
    if not path.is_file():return None
    try:
        db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2);db.row_factory=sqlite3.Row
        try:return [dict(r) for r in db.execute(sql,args)]
        finally:db.close()
    except sqlite3.Error:return None
def twin():
    from monitor import snapshot
    host=snapshot(); inv=read_json(STATE/"inventory.json",{})
    projects=read_json(ROOT/"config.json",{}).get("streams",[])
    q=rows(STATE/"scheduler.sqlite3","SELECT kind,status,COUNT(*) AS count FROM jobs GROUP BY kind,status ORDER BY kind,status")
    idx=rows(STATE/"olie/memory.sqlite3","SELECT project,commit_id,docs,chunks,vectors FROM index_runs ORDER BY project")
    deps=rows(STATE/"coordination.sqlite3","SELECT status,COUNT(*) AS count FROM dependencies GROUP BY status")
    leases=rows(STATE/"oracle.sqlite3","SELECT COUNT(*) AS count FROM leases")
    return {"observed_at":now(),"host":host,"registered_hosts":1,"remote_host_dispatch_verified":False,
            "gpu_utilization_percent":None,"neural_engine_utilization_percent":None,"memory_utilization_percent":None,
            "projects":[{"name":p["name"],"repo":p.get("repo")} for p in projects],
            "inventory":{"observed_at":inv.get("observed_at"),"repositories":len(inv.get("repositories",[])),"matched_checkouts":inv.get("matched_checkouts")},
            "queue":q,"knowledge_indices":idx,"dependencies":deps,"active_reservations":leases[0]["count"] if leases else None,
            "note":"Read-only observed host and last recorded inventory. Missing metrics are unknown, not zero."}
def plan(project,intent,data_class):
    from coordination import project as canonical
    from olie_intelligence import route
    p=canonical(project); r=route(intent,data_class,p)
    deps=rows(STATE/"coordination.sqlite3","SELECT requires,status FROM dependencies WHERE project=? ORDER BY requires",(p,))
    steps=[{"engine":"Hippocampus","action":"Recover scoped knowledge and verify source commits"},
           {"engine":"Atlas","action":"Review project dependencies and checkout"},
           {"engine":"Sentinel","action":"Enforce current resource and disclosure gates"},
           {"engine":"Cortex","action":"Select reviewed processing route"},
           {"engine":"Auditor","action":"Validate output and report limitations"},
           {"engine":"Evolution","action":"Record measured results and evidence"}]
    return {"project":p,"routing":r,"dependencies":deps,"steps":steps,"dispatch":False,"automatic_changes":False}
def comparable_history(records,minimum=5):
    """Only exact recorded parameters share a group; session IDs are not workload context."""
    groups={}
    for r in records:
        try:
            p=json.loads(r["params"])
            if r["kind"] not in ("swift-test","cmake-build") or not all(p.get(k) for k in ("project","checkout","commit","branch","repo")):continue
            p.pop("session",None)
            elapsed=(dt.datetime.fromisoformat(r["finished"])-dt.datetime.fromisoformat(r["started"])).total_seconds()
            if elapsed<0:continue
            key=(r["kind"],json.dumps(p,sort_keys=True));groups.setdefault(key,[]).append((elapsed,r["status"]))
        except (ValueError,TypeError,KeyError,AttributeError):continue
    result=[]
    for (kind,key),samples in groups.items():
        p=json.loads(key);n=len(samples);good=[v for v,s in samples if s=="succeeded"]
        result.append({"recipe":kind,"project":p["project"],"commit":p["commit"],"observations":n,"successful":len(good),
          "status":"descriptive_baseline" if len(good)>=minimum else "insufficient_comparable_observations",
          "median_success_seconds":round(statistics.median(good),3) if len(good)>=minimum else None,
          "predicted_memory_mib":None,"predicted_failure_probability":None})
    return result
def predict():
    r=rows(STATE/"scheduler.sqlite3","SELECT kind,params,status,started,finished FROM jobs WHERE kind IN ('swift-test','cmake-build') AND status IN ('succeeded','failed') AND started IS NOT NULL AND finished IS NOT NULL ORDER BY id DESC LIMIT 200")
    groups=comparable_history(r or [])
    return {"status":"observed_history" if groups else "no_comparable_build_history","groups":groups,"note":"Exact recorded workload metadata only; toolchain/cache/resource conditions not guaranteed equivalent. Descriptive duration, not a validated prediction."}
def audit():
    p=read_json(ROOT/"protocol.json",{}); reg=registry(); names=[x["name"] for x in reg["engines"]]
    checks=[{"check":"37 protocol sections","passed":len(p.get("sections",[]))==37},
            {"check":"18 uniquely registered engines","passed":len(names)==len(set(names))==18}]
    for rel in ("olie/memory.sqlite3","olie/retrieval-metrics.sqlite3","continuous-learning.sqlite3","coordination.sqlite3"):
        path=STATE/rel
        try:ok=path.is_file() and not path.is_symlink() and (path.stat().st_mode&0o077)==0
        except OSError:ok=False
        checks.append({"check":"Private mode: "+rel,"passed":ok})
    check=rows(STATE/"scheduler.sqlite3","SELECT COUNT(*) AS count FROM jobs WHERE status='running'")
    return {"checks":checks,"running_or_interrupted_jobs":check[0]["count"] if check else None,
            "recovery":"Review interrupted job logs and verified Git checkpoints; do not reset or restore automatically",
            "automatic_repair":False,"independent_product_validation":False}
def transfer_candidate(source,target,topic,reference):
    from coordination import project
    a,b=project(source),project(target)
    if a==b:raise ValueError("Select distinct source and target projects")
    if not topic.strip() or len(topic)>160 or not reference.strip() or len(reference)>300:raise ValueError("Bounded topic/reference required")
    # Proposal only. No raw source retrieval, changes, or assertion that a reference is validated.
    import hashlib
    key=hashlib.sha256(json.dumps([a,b,topic.strip().casefold(),reference.strip()],ensure_ascii=False).encode()).hexdigest()
    return {"candidate_id":key,"source":a,"target":b,"topic":topic,"reference":reference,
            "status":"candidate_review_required","checks":["Verify source commit and comparable benchmark evidence","Review target architectural differences and license","Test in isolated worktree","Measure regressions before adoption"],"automatic_application":False}
def candidate_store(candidate,path=None):
    if path is None:path=HOME/"transfer-candidates.sqlite3"
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path,timeout=5) as db:
        os.chmod(path,0o600)
        db.execute("CREATE TABLE IF NOT EXISTS candidates(id TEXT PRIMARY KEY, created TEXT, payload TEXT)")
        cur=db.execute("INSERT OR IGNORE INTO candidates VALUES(?,?,?)",(candidate["candidate_id"],now(),json.dumps(candidate,ensure_ascii=False)))
        return {"candidate":candidate,"created":cur.rowcount==1,"state":"candidate_only"}
def candidates():
    r=rows(HOME/"transfer-candidates.sqlite3","SELECT created,payload FROM candidates ORDER BY created DESC LIMIT 50")
    return [{"created":x["created"],**json.loads(x["payload"])} for x in (r or [])]
def status():
    reg=registry()
    return {"name":reg["name"],"revision":reg["revision"],"engines":reg["engines"],"advanced":reg["advanced"],"technologies":reg["technologies"],"twin":twin(),"prediction":predict(),"audit":audit(),"transfer_candidate_count":len(candidates())}
def main(argv=None):
    a=argparse.ArgumentParser(description=__doc__);sp=a.add_subparsers(dest="cmd",required=True)
    for name in ("status","twin","predict","audit","candidates"):sp.add_parser(name)
    x=sp.add_parser("plan");x.add_argument("project");x.add_argument("intent");x.add_argument("--data-class",choices=["local_only","private","public"],default="local_only")
    x=sp.add_parser("transfer-candidate");x.add_argument("source");x.add_argument("target");x.add_argument("--topic",required=True);x.add_argument("--reference",required=True);x.add_argument("--record",action="store_true")
    x=sp.add_parser("export");x.add_argument("--drive",type=Path,required=True)
    v=a.parse_args(argv)
    if v.cmd=="plan":out=plan(v.project,v.intent,v.data_class)
    elif v.cmd=="transfer-candidate":
        out=transfer_candidate(v.source,v.target,v.topic,v.reference)
        if v.record:out=candidate_store(out)
    elif v.cmd=="candidates":out=candidates()
    elif v.cmd=="twin":out=twin()
    elif v.cmd=="predict":out=predict()
    elif v.cmd=="audit":out=audit()
    else:
        out=status()
        if v.cmd=="export":
            dest=v.drive.expanduser()
            if dest.name!="XTREME Development Orchestrator" or not dest.is_dir():raise ValueError("Dedicated Drive folder required")
            # Full inventory is local; cloud report contains registry and aggregate counts only.
            local=out["twin"]; compact={**out,"twin":{k:v for k,v in local.items() if k not in ("projects","knowledge_indices")}}
            compact["twin"]["project_count"]=len(local["projects"]);compact["twin"]["index_count"]=len(local["knowledge_indices"] or [])
            HOME.mkdir(parents=True,exist_ok=True)
            from platform_operations import report_lock
            with report_lock():atomic(HOME/"platform-status.json",json.dumps(out,ensure_ascii=False,indent=2)+"\n")
            atomic(dest/"ORACLE-PLATFORM.md","# ORACLE Universal Intelligence Platform\n\n"+json.dumps(compact,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(out,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
