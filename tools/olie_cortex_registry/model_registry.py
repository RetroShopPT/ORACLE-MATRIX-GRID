"""Read-only OLIE model inventory, evidence-aware Cortex routing and local summary."""
import argparse, datetime as dt, json, os, re, sqlite3, sys
from pathlib import Path
import tempfile

BASE="Qwen2.5-Coder-1.5B-Instruct-4bit"
PINS={
 BASE:("b3252a2f97102b1fb1571fec2c9b27219a8536be",880169718,"code"),
 "Qwen2.5-Coder-0.5B-Instruct-4bit":("6b16732e5af5cd9bd600186ad59fa618867ef7a4",289598875,"code"),
 "Qwen3-0.6B-4bit":("73e3e38d981303bc594367cd910ea6eb48349da8",351383618,"general")
}
FILES={"added_tokens.json","config.json","merges.txt","model.safetensors","model.safetensors.index.json","special_tokens_map.json","tokenizer.json","tokenizer_config.json","vocab.json"}
def read(path,maximum=262144):
    try:
        if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=maximum:return {}
        data=json.loads(path.read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}
def count_db(path,queries):
    if path.is_symlink() or not path.is_file():return {}
    try:
        with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2) as db:
            return {k:db.execute(sql).fetchone()[0] for k,sql in queries.items()}
    except sqlite3.Error:return {}
def catalog_sizes(home,catalog):
    result={}
    for m in catalog.get("models",[]):
        if not isinstance(m,dict) or m.get("id") not in PINS or m.get("revision")!=PINS[m["id"]][0] or m.get("license")!="apache-2.0":continue
        files=m.get("files",{})
        if not isinstance(files,dict) or set(files)!=FILES:continue
        if not all(isinstance(v,list) and len(v)==2 and type(v[0]) is int and v[0]>0 for v in files.values()):continue
        result[m["id"]]={k:v[0] for k,v in files.items()}
    base=read(home/"mlx-model.json")
    files=base.get("files",{})
    if base.get("model")==BASE and base.get("revision")==PINS[BASE][0] and base.get("license")=="apache-2.0" and isinstance(files,dict) and set(files)==FILES and all(isinstance(v,dict) and type(v.get("size")) is int and v["size"]>0 for v in files.values()):
        result[BASE]={k:v["size"] for k,v in files.items()}
    return result
def inspect(home,catalog):
    sizes=catalog_sizes(home,catalog);out=[]
    for name,(rev,expected,role) in PINS.items():
        base=name==BASE; report=read(home/("mlx-model.json" if base else "candidate-"+name+".json"))
        expected_status="downloaded_verified" if base else "downloaded_verified_not_benchmarked"
        manifest=sizes.get(name,{})
        folder=home/"models"/name
        try:
            complete=bool(manifest) and sum(manifest.values())==expected and folder.is_dir() and not folder.is_symlink() and not folder.parent.is_symlink() and all((folder/k).is_file() and not (folder/k).is_symlink() and (folder/k).stat().st_size==v for k,v in manifest.items())
        except OSError:complete=False
        admission=complete and report.get("status")==expected_status and report.get("model")==name and report.get("revision")==rev and report.get("bytes")==expected
        bench=read(home/("mlx-model-benchmark.json" if base else "candidate-bench-"+name+".json"))
        passed=total=0
        if admission and bench.get("model")==name and bench.get("revision")==rev and bench.get("offline") is True:
            if base and bench.get("status")=="validated":
                rows=bench.get("results",[])
                if isinstance(rows,list) and 0<len(rows)<=100 and all(isinstance(r,dict) and type(r.get("passed")) is bool for r in rows):
                    passed=sum(r["passed"] for r in rows);total=len(rows)
            elif not base and bench.get("status")=="diagnostic_measured":
                rows=bench.get("rows",[])
                if isinstance(rows,list) and len(rows)==12 and all(isinstance(r,dict) and type(r.get("passed")) is bool for r in rows):
                    passed=sum(r["passed"] for r in rows);total=len(rows)
        state="not_admitted" if not admission else "verified_download_pending_evaluation" if not total else "limited_diagnostic_observed"
        out.append({"id":name,"revision":rev,"bytes":expected,"role":role,"status":state,"files_size_checked":complete,"previous_integrity_record":admission,"hash_rechecked":False,"diagnostic_passed":passed,"diagnostic_total":total,"automatic_promotion":False})
    return out
def route(models,heavy_allowed,runtime_ready,kind,privacy):
    if kind not in ("exact","code","research","general") or privacy not in ("private","local_only","public"):raise ValueError("Invalid classification")
    eligible=[m for m in models if m["id"]==BASE and m["status"]=="limited_diagnostic_observed" and m["diagnostic_total"]>=2 and m["diagnostic_passed"]==m["diagnostic_total"]]
    result={"kind":kind,"privacy":privacy,"automatic_external_transfer":False,"automatic_spend":False,"execution_started":False,"promotion":False}
    if kind=="exact":return {**result,"route":"deterministic_local","model":None}
    if heavy_allowed and runtime_ready and eligible:
        return {**result,"route":"local_reviewed_base_candidate","model":BASE,"reason":"Limited diagnostic only; independent task-specific validation required"}
    return {**result,"route":"reviewed_public_handoff_or_defer" if privacy=="public" else "defer_local","model":None,"reason":"Model evaluation or live resource guard unavailable"}
def rag_freshness(path,checkout_head):
    """Only compare recorded commit to authorized current checkout; no snippets."""
    if path.is_symlink() or not path.is_file():return {}
    try:
        with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=2) as db:
            rows=db.execute("SELECT project,commit_id FROM index_runs LIMIT 100").fetchall()
    except sqlite3.Error:return {}
    counts={"current_projects":0,"stale_projects":0,"unverified_projects":0}
    for project,commit in rows:
        try: head=checkout_head(project)
        except (ValueError,OSError,RuntimeError):head=None
        if not isinstance(head,str) or not re.fullmatch(r"[a-f0-9]{40}",head):counts["unverified_projects"]+=1
        elif head==commit:counts["current_projects"]+=1
        else:counts["stale_projects"]+=1
    return counts

def next_actions(rag,metrics,models,heavy_allowed,runtime_ready):
    out=[]
    if rag.get("stale_projects",0)>0:out.append({"module":"Hippocampus","action":"refresh_stale_lexical_indexes","status":"review_local"})
    if rag.get("indexed_projects",0)>rag.get("semantic_projects",0):out.append({"module":"OLIE Memory","action":"regenerate_current_semantic_vectors","status":"review_local" if heavy_allowed else "blocked_resource_gate"})
    if any(m["status"]=="verified_download_pending_evaluation" for m in models):out.append({"module":"OLIE Benchmark","action":"run_independent_model_diagnostics","status":"review_local" if heavy_allowed and runtime_ready else "blocked_resource_gate"})
    if metrics.get("job_observations",0)<10:out.append({"module":"OLIE Predictor","action":"collect_more_comparable_scheduler_outcomes","status":"insufficient_data"})
    return out

def build_snapshot(root,catalog,guardian,runtime_ready,checkout_head=None,engine_probe=None):
    state=root/"state";home=state/"olie";models=inspect(home,catalog);g=guardian(True)
    metrics=count_db(state/"continuous-learning.sqlite3",{"host_observations":"SELECT count(*) FROM host_samples","job_observations":"SELECT count(*) FROM job_outcomes"})
    metrics.update(count_db(home/"rag-refresh-history.sqlite3",{"rag_refresh_events":"SELECT count(*) FROM cycles"}))
    rag=count_db(home/"memory.sqlite3",{"indexed_projects":"SELECT count(*) FROM index_runs","indexed_chunks":"SELECT count(*) FROM chunks","semantic_vectors":"SELECT count(*) FROM vectors","semantic_projects":"SELECT count(*) FROM index_runs WHERE vectors>0"})
    if checkout_head:rag.update(rag_freshness(home/"memory.sqlite3",checkout_head))
    engines={}
    if engine_probe:
        d=engine_probe(); engines={"registered":d["engine_count"],"states":d["engine_states"],"fully_validated":d["fully_validated"],"report_integrity":d["evidence"]["report_integrity"],"vault_permissions":d["evidence"]["vault_permissions"]}
    return {"schema":"olie.cortex-registry.v1","observed_at":dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),"models":models,"heavy_allowed":g["allowed"],"runtime_ready":runtime_ready,"blocked_reasons":g["reasons"],"learning":metrics,"rag":rag,"engines":engines,"next_actions":next_actions(rag,metrics,models,g["allowed"],runtime_ready),"pending_evaluations":[m["id"] for m in models if m["status"]=="verified_download_pending_evaluation"],"automatic_external_transfer":False,"automatic_spend":False,"automatic_training":False,"note":"Prior verified admission plus current file size checks; not a fresh weight hash or quality claim."}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["refresh","route"]);p.add_argument("--kind",default="code");p.add_argument("--privacy",default="private");a=p.parse_args()
    root=Path.home()/"Developer/ORACLE-MATRIX-GRID";sys.path.insert(0,str(root))
    from olie import guardian
    from mlx_lm_runtime import ready
    from mlx_runtime import sufficient
    from orchestrator import ROOT,atomic
    if ROOT.resolve()!=root.resolve():raise ValueError("ORACLE root mismatch")
    catalog=read(root/"tools/olie_local_candidates/candidates.json")
    from host_engine import project_checkout
    from federated_rag import head
    import subprocess
    scopes={"ORACLE":root}
    def checked_head(project):
        if project not in scopes:return None
        try:return head(project_checkout(project,scopes[project])[0])
        except subprocess.SubprocessError:return None
    from engine_health import inspect as engine_probe
    d=build_snapshot(root,catalog,guardian,ready(),checked_head,engine_probe if a.command=="refresh" else None)
    if a.command=="refresh":
        if not sufficient(0):raise SystemExit("Disk gate")
        atomic(root/"state"/"olie-cortex-registry.json",json.dumps(d,indent=2)+"\n")
        print(json.dumps(d,indent=2))
    else:print(json.dumps(route(d["models"],d["heavy_allowed"],d["runtime_ready"],a.kind,a.privacy),indent=2))
if __name__=="__main__":main()
