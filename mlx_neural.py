"""Experimental MLX policy-student training with independent Python validation."""
import argparse, datetime as dt, fcntl, json, math, subprocess, sys, time
from pathlib import Path
from mlx_runtime import TARGET, sufficient
from olie import guardian
from orchestrator import ROOT, atomic
from neural_engine import rows, HOLDOUT, initialize, loss, correct
from training_engine import digest
STATE=ROOT/"state"; REPORT=STATE/"mlx-neural.json"
SCRIPT="""import sys,json,time
sys.path.insert(0,sys.argv[1])
import mlx.core as mx
d=json.load(sys.stdin);mx.set_default_device(mx.gpu)
x=mx.array([v[0] for v in d['train']],dtype=mx.float32);y=mx.array([v[1] for v in d['train']],dtype=mx.float32)
p={k:mx.array(v,dtype=mx.float32) for k,v in d['initial'].items()}
def objective(p):
 z=mx.tanh(x@p['w'].T+p['b'])@p['v']+p['c']
 return mx.mean(mx.logaddexp(mx.zeros_like(z),z)-y*z)
grad=mx.value_and_grad(objective);t=time.monotonic()
for i in range(500):
 _,g=grad(p);p={k:v-0.8*g[k] for k,v in p.items()};mx.eval(*p.values())
print(json.dumps({'weights':{k:v.tolist() for k,v in p.items()},'fit_ms':round((time.monotonic()-t)*1000,3),'epochs':500,'device':'gpu'}))
"""
def validate(result):
    data=rows();tr=[r for r in data if r[0] not in HOLDOUT];hold=[r for r in data if r[0] in HOLDOUT]
    m=result["weights"];before=loss(initialize(),tr);after=loss(m,tr);n=correct(m,hold);full=correct(m,data)
    return {"status":"validated" if math.isfinite(after) and after<before and n==len(hold) and full==len(data) else "candidate_rejected",
            "initial_loss":before,"final_loss":after,"holdout_correct":n,"holdout_total":len(hold),"domain_correct":full,"domain_total":len(data),
            "weights_sha256":digest(m),"epochs":result["epochs"],"fit_ms":result["fit_ms"],"device":result["device"],"synthetic":True,"authority":False,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()}
def run(auto=False):
    if (STATE/"neural.paused").exists():return {"status":"paused"}
    from self_evolution import git
    commit=git(ROOT,"rev-parse","HEAD").decode().strip();bucket=int(time.time())//3600
    if auto:
        if git(ROOT,"status","--porcelain"):return {"status":"deferred_dirty"}
        try:last=json.loads(REPORT.read_text())
        except (OSError,ValueError):last={}
        if last.get("commit")==commit and last.get("bucket")==bucket:return {"status":"already_observed"}
    if not TARGET.is_dir() or not sufficient(0):return {"status":"deferred","reason":"core missing or storage reserve"}
    g=guardian(True)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    with (STATE/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        data={"train":[r for r in rows() if r[0] not in HOLDOUT],"initial":initialize()}
        r=subprocess.run([sys.executable,"-I","-B","-c",SCRIPT,str(TARGET)],input=json.dumps(data),capture_output=True,text=True,timeout=60)
        if r.returncode:return {"status":"failed","exit_code":r.returncode}
        if not guardian(True)["allowed"]:return {"status":"deferred_after_training"}
        raw=json.loads(r.stdout.splitlines()[-1]);result=validate(raw);result.update({"commit":commit,"bucket":bucket,"automatic":auto})
        if result["status"]=="validated":atomic(STATE/"mlx-neural-weights.json",json.dumps(raw["weights"],indent=2)+"\n")
        atomic(REPORT,json.dumps(result,indent=2)+"\n");return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);a=p.parse_args(argv)
    print(json.dumps(run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"},indent=2))
if __name__=="__main__":main()
