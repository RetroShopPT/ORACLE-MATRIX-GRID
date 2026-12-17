"""R20 target-language synthesis and bounded offline QLoRA. No arbitrary source, no external calls."""
import argparse,datetime as dt,fcntl,json,math,os,signal,subprocess,sys,tempfile,time,hashlib
from pathlib import Path
from target_curriculum import LANGS,normalize,curriculum,fingerprint
from target_harness import run_cases
from model_output_gate import canonical_candidate,report as format_report
from olie_dataset_policy import audit as audit_dataset,from_curriculum as curriculum_manifest
from mlx_programming import SCRIPT
from mlx_model import MODEL, MODELS, REV, REPORT as MODEL_REPORT
from mlx_lm_runtime import ready, gate_wait, CORE, TARGET as LM
from mlx_runtime import HOME,sufficient
from olie import guardian
from orchestrator import ROOT,atomic,MIN_FREE_GIB
from scheduler import disk_floor_ok
from code_synthesis import PAUSE,DAY,HISTORY as R19_HISTORY,ATTEMPT as R19_ATTEMPT
REPORT=HOME/"target-synthesis-r20.json";HISTORY=HOME/"target-synthesis-history.json";ATTEMPT=HOME/"target-synthesis-attempt.json";PENDING=HOME/"target-synthesis-pending.json"
def read(path,default):
    try:return json.loads(path.read_text())
    except (OSError,ValueError):return default
def today_used(bucket,auto):
    if any(x.get("bucket")==bucket for x in read(HISTORY,[])) or read(ATTEMPT,{}).get("bucket")==bucket:return True
    if auto and (any(x.get("bucket")==bucket for x in read(R19_HISTORY,[])) or read(R19_ATTEMPT,{}).get("bucket")==bucket):return True
    return False
def score(raw,hold,p):
    if len(raw["base"])!=len(hold) or len(raw["candidate"])!=len(hold):raise ValueError("prediction count")
    result={};flags={};complete=True
    format_diagnostics={variant:format_report(raw[variant],hold) for variant in ("base","candidate")}
    for variant in ("base","candidate"):
        flags[variant]=[False]*len(hold);out={}
        for lang in LANGS:
            ids=[]
            for i,r in enumerate(hold):
                if r["family"]!=lang:continue
                canonical,_kind=canonical_candidate(lang,raw[variant][i])
                if canonical is not None:ids.append((i,canonical))
            # Recheck shared resources before every native/GPU/HDL batch.
            if ids and not guardian(True)["allowed"]:
                detail={"status":"deferred","total":len(ids),"passed":[]}
            else:detail=run_cases(lang,[(canonical,hold[i]["spec"]) for i,canonical in ids],p/(variant+lang))
            out[lang]=detail
            if detail["status"]=="validated" and len(detail["passed"])==len(ids):
                for (i,_),v in zip(ids,detail["passed"]):flags[variant][i]=bool(v)
            elif detail["status"]!="no_candidates":complete=False
        result[variant]=out
    b=sum(flags["base"]);c=sum(flags["candidate"]);reg=sum(x and not y for x,y in zip(flags["base"],flags["candidate"]))
    loss=[raw[x] for x in ("initial_loss","final_loss","heldout_initial_loss","heldout_final_loss")]
    passed=complete and all(math.isfinite(x) for x in loss) and loss[1]<loss[0] and loss[3]<=loss[2]*1.05+.01 and c>b and reg==0
    return {**{k:v for k,v in raw.items() if k not in ("base","candidate")},"per_language":result,"format_diagnostics":format_diagnostics,"baseline_pass":b,"candidate_pass":c,"holdout_total":len(hold),"regressions":reg,"status":"candidate_review_required" if passed else "candidate_rejected" if complete else "inconclusive_toolchain","promoted":False}
def run(auto=False,bucket=None):
    if PAUSE.exists():return {"status":"paused"}
    if auto and subprocess.check_output(["git","-C",str(ROOT),"status","--porcelain"],timeout=5).strip():return {"status":"deferred_dirty"}
    if not ready() or not MODEL_REPORT.is_file():return {"status":"unavailable"}
    if not sufficient(128*1024**2):return {"status":"disk_gate"}
    bucket=int(time.time())//DAY if bucket is None else bucket
    if today_used(bucket,auto):return {"status":"already_attempted_today"}
    g=guardian(True) if auto else gate_wait(30)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        if today_used(bucket,auto):return {"status":"already_attempted_today"}
        train,hold=curriculum(bucket);digest=fingerprint(train,hold)
        dataset_audit=audit_dataset(curriculum_manifest(train,hold))
        if dataset_audit["status"]!="validated_synthetic_manifest":return {"status":"dataset_gate_rejected","audit":dataset_audit}
        if any(x.get("dataset_sha256")==digest for x in read(HISTORY,[])):return {"status":"dataset_already_evaluated"}
        atomic(ATTEMPT,json.dumps({"bucket":bucket,"dataset_sha256":digest,"automatic":auto},indent=2)+"\n")
        with tempfile.TemporaryDirectory(prefix="targets-",dir=HOME) as t:
            p=Path(t);proof={}
            for lang in LANGS:
                if not guardian(True)["allowed"]:return {"status":"deferred_before_teacher","teacher":proof}
                cases=[(r["answer"],r["spec"]) for r in train+hold if r["family"]==lang]
                proof[lang]=run_cases(lang,cases,p/("teacher-"+lang))
                if proof[lang]["status"]!="validated" or not all(proof[lang]["passed"]):return {"status":"teacher_toolchain_failure","teacher":proof}
            if not guardian(True)["allowed"]:return {"status":"deferred_before_training","teacher":proof}
            script=SCRIPT.replace("max_tokens=40","max_tokens=24").replace("learning_rate=1e-4","learning_rate=4e-5")
            adapter=p/"adapter.safetensors";payload=p/"data.json";payload.write_text(json.dumps({"train":train,"hold":hold}))
            env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t}
            for key in ("OPENAI_API_KEY","ANTHROPIC_API_KEY","GEMINI_API_KEY","HF_TOKEN"):env.pop(key,None)
            with payload.open("rb") as inp,(p/"output").open("wb") as out,(p/"error").open("wb") as err:
                proc=subprocess.Popen([sys.executable,"-I","-B","-c",script,str(LM),str(CORE),str(MODELS/MODEL),str(adapter)],stdin=inp,stdout=out,stderr=err,cwd=p,env=env,start_new_session=True)
                deadline=time.monotonic()+180
                while proc.poll() is None:
                    if time.monotonic()>deadline or not disk_floor_ok(ROOT,MIN_FREE_GIB) or (p/"output").stat().st_size>1024*1024 or (p/"error").stat().st_size>1024*1024:
                        os.killpg(proc.pid,signal.SIGTERM)
                        try:proc.wait(timeout=3)
                        except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                        return {"status":"bounded_training_stopped","teacher":proof}
                    time.sleep(.5)
            if proc.returncode:return {"status":"training_failed","exit_code":proc.returncode,"teacher":proof}
            raw=json.loads((p/"output").read_text().splitlines()[-1]);data=score(raw,hold,p)
            data.update({"bucket":bucket,"automatic":auto,"model":MODEL,"revision":REV,"dataset_sha256":digest,"train_examples":len(train),"dataset_policy":dataset_audit,"teacher_compile":proof,"teacher":"synthetic ChatGPT-authored target syntax; independent byte oracle; response-level supervision not logits","private_code_used":False,"external_calls":False,"adapter_persisted":False,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()})
            if data["status"]=="candidate_review_required" and adapter.is_file() and adapter.stat().st_size<16*1024**2 and sufficient(0):
                sha=hashlib.sha256(adapter.read_bytes()).hexdigest();dest=HOME/"target-adapters";dest.mkdir(exist_ok=True)
                target=dest/(sha+".safetensors")
                # Bounded retention only, no deletion or automatic reload/promotion.
                if target.is_file() and not target.is_symlink() and hashlib.sha256(target.read_bytes()).hexdigest()==sha:data.update({"candidate_sha256":sha,"adapter_persisted":True})
                elif not target.exists() and not target.is_symlink() and len(list(dest.glob("*.safetensors")))<4:
                    adapter.rename(target);data.update({"candidate_sha256":sha,"adapter_persisted":True})
            atomic(REPORT,json.dumps(data,indent=2)+"\n")
            hist=read(HISTORY,[]);hist.append({k:data[k] for k in ("bucket","dataset_sha256","status","baseline_pass","candidate_pass","observed_at")});atomic(HISTORY,json.dumps(hist[-90:],indent=2)+"\n");return data
def queue():
    if not sufficient(0):return {"status":"disk_gate"}
    data=read(PENDING,{})
    if data.get("status")=="pending" and data.get("expires",0)>time.time():return {"status":"already_pending","expires":data["expires"]}
    data={"status":"pending","requested_at":time.time(),"expires":time.time()+86400,"kind":"explicit_user_requested_r20","automatic_promotion":False}
    atomic(PENDING,json.dumps(data,indent=2)+"\n");return data
def run_pending():
    data=read(PENDING,{})
    if data.get("status")!="pending":return {"status":"no_pending"}
    if data.get("expires",0)<=time.time():
        if sufficient(0):
            data["status"]="expired";atomic(PENDING,json.dumps(data,indent=2)+"\n")
        return {"status":"expired"}
    if PAUSE.exists():return {"status":"pending_paused"}
    if subprocess.check_output(["git","-C",str(ROOT),"status","--porcelain"],timeout=5).strip():return {"status":"pending_dirty"}
    if not guardian(True)["allowed"]:return {"status":"pending_resource_gate"}
    result=run(auto=False)
    if result["status"] in ("deferred","worker_busy","disk_gate"):return {"status":"pending_resource_gate"}
    if sufficient(0):
        data.update({"status":"finished","outcome":result["status"],"finished":time.time()});atomic(PENDING,json.dumps(data,indent=2)+"\n")
    return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status","queue","pending"]);a=p.parse_args(argv)
    print(json.dumps(run() if a.command=="run" else queue() if a.command=="queue" else read(PENDING,{"status":"no_pending"}) if a.command=="pending" else read(REPORT,{"status":"not_observed"}),indent=2))
if __name__=="__main__":main()
