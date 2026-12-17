"""Small CPU-only neural eligibility student, no LLM training or authority."""
import argparse, datetime as dt, fcntl, itertools, json, math, random, re, time
from pathlib import Path
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import disk_floor_ok
from monitor import snapshot
from self_evolution import git, unoccupied
from training_engine import safe_read, digest
from olie_intelligence import plan_route
STATE=ROOT/"state"; FEATURES=("heavy","foundation","mlx","model_available")
HIDDEN=8; EPOCHS=500; RATE=.08; SEED=23
# Engineering coverage split chosen to retain all minimal positive and negative
# cases. Validation is finite policy fidelity, not independent generalization.
HOLDOUT={(0,1,0,0),(0,0,1,1),(1,1,1,0),(1,1,1,1)}
def rows():
    return [(x,int(plan_route("generation","local_only",True,bool(x[0]),bool(x[2]),bool(x[3]),False,bool(x[1]))["route"] in ("local_foundation_candidate","local_llm_candidate"))) for x in itertools.product((0,1),repeat=4)]
def initialize():
    rng=random.Random(SEED)
    return {"w":[[rng.uniform(-.6,.6) for _ in range(4)] for _ in range(HIDDEN)],
            "b":[0.]*HIDDEN,"v":[rng.uniform(-.6,.6) for _ in range(HIDDEN)],"c":0.}
def forward(m,x):
    if len(x)!=4 or any(type(a) not in (int,bool) or a not in (0,1) for a in x):raise ValueError("Four binary features required")
    h=[math.tanh(sum(a*z for a,z in zip(row,x))+q) for row,q in zip(m["w"],m["b"])]
    logit=sum(a*z for a,z in zip(m["v"],h))+m["c"]
    return h,1/(1+math.exp(-max(-40,min(40,logit))))
def loss(m,data):
    return sum(-y*math.log(max(1e-12,forward(m,x)[1]))-(1-y)*math.log(max(1e-12,1-forward(m,x)[1])) for x,y in data)/len(data)
def correct(m,data):return sum((forward(m,x)[1]>=.5)==y for x,y in data)
def train(guard=lambda:True,epochs=EPOCHS):
    data=rows();tr=[r for r in data if r[0] not in HOLDOUT];hold=[r for r in data if r[0] in HOLDOUT]
    m=initialize();before=loss(m,tr);start=time.perf_counter_ns()
    if not 1<=epochs<=EPOCHS:raise ValueError("Epoch cap")
    for e in range(epochs):
        if e%25==0 and not guard():return {"status":"deferred_during_training","passed":False}
        for x,y in tr:
            h,p=forward(m,x);err=p-y
            delta=[err*a*(1-z*z) for a,z in zip(m["v"],h)]
            for i in range(HIDDEN):
                m["v"][i]-=RATE*err*h[i];m["b"][i]-=RATE*delta[i]
                for j in range(4):m["w"][i][j]-=RATE*delta[i]*x[j]
            m["c"]-=RATE*err
    after=loss(m,tr);n=correct(m,hold);full=correct(m,data)
    result={"architecture":"4-8-1 tanh/sigmoid MLP","parameters":49,"epochs":epochs,"seed":SEED,"features":list(FEATURES),
            "dataset_sha256":digest(data),"weights_sha256":digest(m),"weights":m,"training_samples":len(tr),
            "holdout_samples":len(hold),"holdout_correct":n,"domain_samples":len(data),"domain_correct":full,
            "initial_training_loss":round(before,6),"final_training_loss":round(after,6),"fit_ms":round((time.perf_counter_ns()-start)/1e6,3),
            "passed":math.isfinite(after) and after<before and n==len(hold) and full==len(data),
            "note":"Synthetic finite policy fidelity only. Holdout coverage was engineered after two exploratory failures; not independent real-world generalization."}
    return result
def eligible(root,state):
    return disk_floor_ok(root,MIN_FREE_GIB+0.02) and unoccupied(state) and snapshot()["host"]["gate"]["heavy_builds"]!="blocked"
def cycle(root=ROOT,state=STATE,auto=False):
    if (state/"neural.paused").exists():return {"status":"paused"}
    if not eligible(root,state):return {"status":"deferred","reason":"resource gate or active reservation"}
    with (state/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"deferred","reason":"worker active"}
        commit=git(root,"rev-parse","HEAD").decode().strip()
        if not re.fullmatch(r"[a-f0-9]{40,64}",commit) or git(root,"status","--porcelain"):return {"status":"deferred","reason":"dirty checkout"}
        bucket=int(time.time())//3600
        path=state/"neural-status.json";last=safe_read(path)
        if last and last.get("commit")==commit and last.get("bucket")==bucket:return {"status":"already_observed","metrics":last["metrics"]}
        # Check disk/reservations repeatedly; no sustained heavy CPU/GPU work.
        candidate=train(lambda:disk_floor_ok(root,MIN_FREE_GIB+0.02) and unoccupied(state))
        if not eligible(root,state):return {"status":"deferred","reason":"resource gate changed"}
        if candidate.get("status")=="deferred_during_training":return candidate
        weights=state/"neural-student.json";previous=safe_read(weights)
        if candidate["passed"]:
            atomic(weights,json.dumps({"commit":commit,**candidate},indent=2)+"\n")
        result={"status":"validated_neural_student" if candidate["passed"] else "candidate_rejected",
                "commit":commit,"bucket":bucket,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),
                "automatic":auto,"metrics":{k:v for k,v in candidate.items() if k!="weights"},
                "previous_preserved":not candidate["passed"] and previous is not None,
                "backend":"Python ARM64 CPU; no dependency download","llm_training":False,"network":False,"automatic_execution":False}
        atomic(path,json.dumps(result,indent=2)+"\n")
        return result
def status(state=STATE):
    return safe_read(state/"neural-status.json") or {"status":"not_observed"}
def compare(features,state=STATE):
    # Informational only: deterministic policy remains authoritative.
    try:
        model=safe_read(state/"neural-student.json")
        current=git(ROOT,"rev-parse","HEAD").decode().strip()
        if not model or not model["passed"] or model["commit"]!=current or digest(model["weights"])!=model["weights_sha256"]:
            return {"status":"missing_stale_or_invalid"}
        p=forward(model["weights"],features)[1]
        return {"eligible_prediction":p>=.5,"probability":round(p,6),"authority":False}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {"status":"invalid_student"}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    for name in ("run","status","pause","resume"):s.add_parser(name)
    x=s.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv)
    if a.cmd=="run":out=cycle()
    elif a.cmd=="pause":atomic(STATE/"neural.paused","paused\n");out={"paused":True}
    elif a.cmd=="resume":(STATE/"neural.paused").unlink(missing_ok=True);out={"paused":False}
    else:
        out=status()
        if a.cmd=="export":
            d=a.drive.expanduser()
            if d.name!="XTREME Development Orchestrator" or not d.is_dir():raise ValueError("Dedicated Drive folder required")
            if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
            atomic(d/"NEURAL-ENGINE.md","# ORACLE Neural Engine\n\n"+json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
