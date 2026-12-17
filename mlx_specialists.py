"""Sequential offline QLoRA trials. Frozen base; no automatic adoption or external calls."""
import argparse, datetime as dt, fcntl, json, math, os, subprocess, sys, tempfile
from pathlib import Path
from advanced_curriculum import GROUPS,rows,check,digest
from mlx_programming import SCRIPT
from mlx_model import MODEL, MODELS, REV, REPORT as MODEL_REPORT
from mlx_lm_runtime import ready, gate_wait, CORE, TARGET as LM
from mlx_runtime import HOME, sufficient
from olie import guardian
from orchestrator import ROOT, atomic
from technology_checks import REPORT as CHECKS
REPORT=HOME/"mlx-specialists.json"
def score(raw,hold):
    if len(raw["base"])!=len(hold) or len(raw["candidate"])!=len(hold):raise ValueError("Missing predictions")
    results=[{"family":r["family"],"kind":r["kind"],"base":check(b,r["answer"]),"candidate":check(c,r["answer"])} for r,b,c in zip(hold,raw["base"],raw["candidate"])]
    base=sum(r["base"] for r in results);candidate=sum(r["candidate"] for r in results)
    losses=[raw[x] for x in ("initial_loss","final_loss","heldout_initial_loss","heldout_final_loss")]
    passed=all(math.isfinite(x) for x in losses) and losses[1]<losses[0] and losses[3]<=losses[2]*1.05+.01 and candidate>base and not any(r["base"] and not r["candidate"] for r in results)
    return {**{k:v for k,v in raw.items() if k not in ("base","candidate")},"baseline_correct":base,"candidate_correct":candidate,"holdout_total":len(hold),"details":results,"status":"candidate_review_required" if passed else "candidate_rejected","promoted":False}
def run():
    if not ready() or not MODEL_REPORT.is_file() or not CHECKS.is_file():return {"status":"unavailable"}
    if not sufficient(128*1024**2):return {"status":"disk_gate"}
    proof=json.loads(CHECKS.read_text());valid={k for k,v in proof["result"].items() if v["status"]=="validated" and v["pairs"]==65536}
    out={"status":"in_progress","model":MODEL,"revision":REV,"private_code_used":False,"automatic_execution":False,"external_calls":False,"teacher":"ChatGPT-authored synthetic traces and code-choice exercises; deterministic labels tied to R17 fixtures","results":{}}
    script=SCRIPT.replace("max_tokens=40","max_tokens=8").replace("learning_rate=1e-4","learning_rate=3e-5")
    for group,langs in GROUPS.items():
        g=gate_wait(30)
        if not g["allowed"] or not sufficient(128*1024**2):
            out["results"][group]={"status":"deferred","reasons":g["reasons"]};continue
        if not set(langs)<=valid:out["results"][group]={"status":"toolchain_not_validated"};continue
        train,hold=rows(group)
        with (ROOT/"state"/"worker.lock").open("a") as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:out["results"][group]={"status":"worker_busy"};continue
            if not guardian(True)["allowed"]:out["results"][group]={"status":"deferred"};continue
            with tempfile.TemporaryDirectory(prefix="specialist-",dir=HOME) as t:
                file=Path(t)/"adapter.safetensors"
                try:r=subprocess.run([sys.executable,"-I","-B","-c",script,str(LM),str(CORE),str(MODELS/MODEL),str(file)],input=json.dumps({"train":train,"hold":hold}),cwd=t,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t},capture_output=True,text=True,timeout=120)
                except subprocess.TimeoutExpired:out["results"][group]={"status":"timeout"};continue
                if r.returncode:
                    atomic(HOME/f"specialist-{group}-error.log",r.stderr[-4000:]);out["results"][group]={"status":"failed","exit_code":r.returncode};continue
                data=score(json.loads(r.stdout.splitlines()[-1]),hold)
                data.update({"languages":list(langs),"train_examples":len(train),"dataset_sha256":digest(train,hold),"adapter_persisted":False})
                # Preserve only review-eligible adapters; never load them automatically.
                if data["status"]=="candidate_review_required" and file.is_file() and file.stat().st_size<16*1024**2 and sufficient(0):
                    import hashlib
                    sha=hashlib.sha256(file.read_bytes()).hexdigest();dest=HOME/"experimental-adapters";dest.mkdir(exist_ok=True)
                    target=dest/(sha+".safetensors")
                    if not target.exists():file.rename(target)
                    data.update({"adapter_persisted":True,"adapter_sha256":sha})
                out["results"][group]=data
        atomic(REPORT,json.dumps(out,indent=2)+"\n")
        print(group, out["results"][group]["status"],flush=True,file=sys.stderr)
    out["status"]="completed";out["observed_at"]=dt.datetime.now(dt.timezone.utc).isoformat();atomic(REPORT,json.dumps(out,indent=2)+"\n");return out
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);a=p.parse_args(argv)
    print(json.dumps(run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"},indent=2))
if __name__=="__main__":main()
