"""Small local policy student, bounded evidence distillation, reviewed model routing.
No LLM weight training, external teacher outputs, execution or network.
"""
import argparse, datetime as dt, fcntl, hashlib, itertools, json, os, re, stat, time
from collections import Counter, defaultdict
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
from monitor import snapshot
from self_evolution import git, unoccupied
from olie_intelligence import INTENTS, DATA_CLASSES, plan_route

STATE=ROOT/"state"; MAX_BYTES=256*1024; FEATURES=("intent","data_class","light","heavy","mlx","model_available","index_available","foundation")
SCHEMA=1
def encode(value):return json.dumps(value,sort_keys=True,separators=(",",":")).encode()
def digest(value):return hashlib.sha256(encode(value)).hexdigest()

def teacher(row):
    # The existing policy is authoritative. Restrict its advisory external
    # review route for private/local-only input, regardless of student output.
    result=plan_route(*row)
    if row[1]!="public" and result["route"]=="authorized_connector_review":
        return "defer_or_local_manual"
    return result["route"]

def dataset():
    rows=[]
    for row in itertools.product(INTENTS,DATA_CLASSES,*[(False,True)]*6):
        # Safety gate: heavy eligibility implies light eligibility.
        if row[3] and not row[2]:continue
        rows.append((row,teacher(row)))
    return rows

def split(rows):
    # Paired-coverage design: reserve a distinct scenario for each setting of
    # a feature known irrelevant to the teacher for that intent. This tests
    # rule fidelity over the finite domain, not open-world generalization.
    train=[];hold=[]
    for row,label in rows:
        i=6 if row[0]=="generation" else 4
        (hold if row[i] else train).append((row,label))
    return train,hold

def majority(rows):
    return min(Counter(label for _,label in rows).items(),key=lambda x:(-x[1],x[0]))[0]
def impurity(rows):
    n=len(rows)
    return 1-sum((v/n)**2 for v in Counter(y for _,y in rows).values())

def fit(rows,features=tuple(range(len(FEATURES)))):
    label=majority(rows)
    if len({y for _,y in rows})==1 or not features:return {"label":label}
    candidates=[]
    for i in features:
        groups=defaultdict(list)
        for row,y in rows:groups[str(row[i])].append((row,y))
        if len(groups)>1:
            loss=sum(len(g)*impurity(g) for g in groups.values())/len(rows)
            candidates.append((loss,i,groups))
    if not candidates:return {"label":label}
    _,i,groups=min(candidates,key=lambda x:(x[0],x[1]))
    return {"feature":i,"fallback":label,"branches":{key:fit(group,tuple(f for f in features if f!=i)) for key,group in sorted(groups.items())}}

def predict(tree,row,depth=0):
    if depth>len(FEATURES):raise ValueError("Invalid tree depth")
    if "label" in tree:return tree["label"]
    i=tree["feature"]
    if type(i)!=int or not 0<=i<len(FEATURES):raise ValueError("Invalid tree feature")
    child=tree["branches"].get(str(row[i]))
    return predict(child,row,depth+1) if child else tree["fallback"]

def evaluate(tree,rows):
    return sum(predict(tree,row)==label for row,label in rows)

def train():
    rows=dataset();tr,hold=split(rows)
    t=time.perf_counter_ns();tree=fit(tr);ms=(time.perf_counter_ns()-t)/1e6
    validation=evaluate(tree,hold);full=evaluate(tree,rows)
    base=majority(tr);baseline=sum(y==base for _,y in hold)
    return {"schema":SCHEMA,"teacher":"local deterministic OLIE policy with private-data guard",
            "features":list(FEATURES),"split_design":"paired coverage of finite synthetic policy scenarios; not independent real-world tasks","dataset_sha256":digest(rows),"tree_sha256":digest(tree),"tree":tree,
            "samples":len(rows),"training_samples":len(tr),"holdout_samples":len(hold),"holdout_correct":validation,
            "holdout_baseline_correct":baseline,"domain_correct":full,"fit_ms":round(ms,3),
            "passed":bool(hold) and validation==len(hold) and full==len(rows)}

def safe_read(path):
    if not path.exists() and not path.is_symlink():return None
    m=path.lstat()
    if not stat.S_ISREG(m.st_mode) or m.st_uid!=os.getuid() or m.st_nlink!=1 or m.st_mode&0o077 or m.st_size>MAX_BYTES:raise ValueError("Unsafe training artifact")
    return json.loads(path.read_text())

def evidence(state):
    # Distill only bounded, aggregate observations, not chat text, model output,
    # credentials, proprietary code, source file excerpts, or arbitrary documents.
    import sqlite3
    def rows(rel,sql):
        p=state/rel
        if not p.is_file() or p.is_symlink():return []
        db=sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True,timeout=2)
        try:return db.execute(sql).fetchall()
        finally:db.close()
    evo=rows("self-evolution.sqlite3","SELECT result FROM cycles ORDER BY id DESC LIMIT 1")
    strategy=None
    if evo:
        x=json.loads(evo[0][0])
        if x.get("audit_passed") and x.get("selected") in ("walk","stack"):
            strategy={"selected":x["selected"],"commit":x["commit"],"files":x["files"],"observed_ns":x["median_ns"],"source":"self-evolution audited local comparison"}
    rag=rows("olie/rag-metrics.sqlite3","SELECT count(*),sum(generation),sum(citation_valid) FROM runs")
    r=rag[0] if rag else (0,0,0)
    plugins=rows("plugin-learning.sqlite3","SELECT count(*),sum(outcome='verified_success') FROM observations")
    p=plugins[0] if plugins else (0,0)
    return {"strategy":strategy,"rag":{"runs":r[0],"generations":r[1] or 0,"valid_reference_ids":r[2] or 0},
            "plugin_observations":{"total":p[0],"session_reported_verified":p[1] or 0},
            "notes":"RAG reference IDs do not prove truth; connector observations are session-reported. No external model output is used for training."}

def cycle(root=ROOT,state=STATE,auto=False):
    if (state/"training.paused").exists():return {"status":"paused"}
    if not disk_floor_ok(root,MIN_FREE_GIB+0.02):return {"status":"deferred","reason":"disk reserve"}
    if snapshot()["host"]["gate"]["heavy_builds"]=="blocked" or not unoccupied(state):return {"status":"deferred","reason":"resource gate or reservation"}
    with (state/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"deferred","reason":"worker active"}
        commit=git(root,"rev-parse","HEAD").decode().strip()
        if not re.fullmatch(r"[a-f0-9]{40,64}",commit) or git(root,"status","--porcelain"):
            return {"status":"deferred","reason":"dirty checkout"}
        bucket=int(time.time())//3600
        path=state/"training-status.json";last=safe_read(path)
        if last and last.get("commit")==commit and last.get("bucket")==bucket:return {"status":"already_observed","metrics":last["metrics"]}
        candidate=train()
        model_path=state/"routing-student.json"
        previous=safe_read(model_path)
        if not disk_floor_ok(root,MIN_FREE_GIB+0.02) or not unoccupied(state):return {"status":"deferred","reason":"resource or reservation changed"}
        metrics={k:v for k,v in candidate.items() if k!="tree"}
        # The student never makes execution or disclosure decisions. No claim
        # of neural model training. Keep previous artifact if candidate fails.
        promoted=candidate["passed"]
        if promoted:
            candidate.update({"commit":commit,"created":dt.datetime.now(dt.timezone.utc).isoformat()})
            if len(encode(candidate))>MAX_BYTES:raise ValueError("Model exceeds size cap")
            atomic(model_path,json.dumps(candidate,indent=2)+"\n")
        result={"status":"validated_policy_student" if promoted else "candidate_rejected",
                "commit":commit,"bucket":bucket,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"automatic":auto,
                "metrics":metrics,"promoted":promoted,"previous_model_preserved":not promoted and previous is not None,
                "knowledge":evidence(state),"neural_training":False,"external_model_training":False,"network":False,
                "authority":"deterministic policy only; never student dispatch"}
        atomic(path,json.dumps(result,indent=2)+"\n")
        return result

def status(state=STATE):
    return safe_read(state/"training-status.json") or {"status":"not_observed"}

def recommendation(intent,data_class,project=None,state=STATE):
    from olie_intelligence import route
    live=route(intent,data_class,project)
    if data_class!="public" and live["route"]=="authorized_connector_review":
        live={**live,"route":"defer_or_local_manual","connectors":[],"reason":"Private or local-only data stays local"}
    try:student=safe_read(state/"routing-student.json")
    except (OSError,ValueError,TypeError):student=None
    comparison=None
    features=live.get("student_features")
    commit=git(ROOT,"rev-parse","HEAD").decode().strip()
    if student and features and student.get("passed") and student.get("commit")==commit and digest(student.get("tree"))==student.get("tree_sha256"):
        try:
            proposed=predict(student["tree"],features)
            comparison={"prediction":proposed,"matches_policy":proposed==live["route"],"authority":False}
        except (ValueError,TypeError,KeyError,AttributeError):comparison={"status":"invalid_student","authority":False}
    neural=None
    if intent=="generation" and features:
        from neural_engine import compare
        neural=compare([features[3],features[7],features[4],features[5]],state)
    from model_benchmarks import summary
    return {"routing":live,"student_comparison":comparison,"neural_comparison":neural,"live_synthetic_model_metrics":summary(state),"automatic_execution":False,"automatic_external_transfer":False,
            "provider_quality":"No comparable live model benchmark; no provider ranking or automatic selection"}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("run","status","pause","resume"):sub.add_parser(name)
    x=sub.add_parser("recommend");x.add_argument("intent",choices=INTENTS);x.add_argument("data_class",choices=DATA_CLASSES);x.add_argument("--project")
    x=sub.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv)
    if a.cmd=="pause":atomic(STATE/"training.paused","paused\n");out={"paused":True}
    elif a.cmd=="resume":(STATE/"training.paused").unlink(missing_ok=True);out={"paused":False}
    elif a.cmd=="run":out=cycle()
    elif a.cmd=="recommend":out=recommendation(a.intent,a.data_class,a.project)
    else:
        out=status()
        if a.cmd=="export":
            d=a.drive.expanduser()
            if d.name!="XTREME Development Orchestrator" or not d.is_dir():raise ValueError("Dedicated Drive folder required")
            if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
            atomic(d/"TRAINING-INTELLIGENCE.md","# ORACLE Training / Model Intelligence / Knowledge Distillation\n\n"+json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
