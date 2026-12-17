"""Experimental, offline QLoRA on verified synthetic cross-language exercises."""
import argparse, datetime as dt, fcntl, json, math, os, re, subprocess, sys, tempfile
from pathlib import Path
from code_curriculum import fingerprint
from mlx_programming import SCRIPT
from mlx_model import MODEL, MODELS, REV, REPORT as MODEL_REPORT
from mlx_lm_runtime import ready, gate_wait, CORE, TARGET as LM
from mlx_runtime import HOME, sufficient
from olie import guardian
from orchestrator import ROOT, atomic
from technology_checks import REPORT as CHECKS
REPORT=HOME/"mlx-technology.json"
EXAMPLES={
"ARM64":"AArch64: add w2,w0,w1; cmp w2,#255; mov w3,#255; csel w0,w2,w3,ls. w0={a}, w1={b}. final w0?",
"NEON":"ARM NEON vqaddq_u8: corresponding unsigned 8-bit lanes are {a} and {b}. output lane?",
"C++":"C++ std::min(255u,{a}u+{b}u). Result?",
"Swift":"Swift UInt8(clamping: {a}+{b}). Result?",
"Metal":"Metal uint min(255u,{a}u+{b}u). Result?",
"Verilog":"Verilog 9-bit n = {{1'b0,a}} + {{1'b0,b}}; s = n[8] ? 8'hff : n[7:0]; a={a}, b={b}. s?",
"VHDL":"VHDL numeric_std: n := resize(a,9)+resize(b,9); if n(8)='1' return 255 else return n(7 downto 0); a={a}, b={b}. Result?"
}
def curriculum(valid):
    def row(lang,a,b):
        return {"family":lang,"prompt":EXAMPLES[lang].format(a=a,b=b)+" Return only the unsigned decimal integer, no explanation.","answer":str(min(255,a+b))}
    # Distinct exact operand pairs, including boundaries; task is reasoning, not code generation.
    train=[row(l,a,b) for i,l in enumerate(EXAMPLES) if l in valid for a,b in [(100+i,180),(20+i,31),(255-i,i)]]
    hold=[row(l,a,b) for i,l in enumerate(EXAMPLES) if l in valid for a,b in [(240+i,19),(120+i,100),(254-i,0)]]
    return train,hold
def check(value,answer):
    return bool(re.fullmatch(r"[0-9]{1,3}",value.strip())) and int(value.strip())==int(answer)
def score(raw,hold):
    if len(raw["base"])!=len(hold) or len(raw["candidate"])!=len(hold):raise ValueError("Missing predictions")
    rows=[{"family":r["family"],"base":check(b,r["answer"]),"candidate":check(c,r["answer"])} for r,b,c in zip(hold,raw["base"],raw["candidate"])]
    base=sum(r["base"] for r in rows);candidate=sum(r["candidate"] for r in rows)
    losses=[raw[x] for x in ("initial_loss","final_loss","heldout_initial_loss","heldout_final_loss")]
    passed=all(math.isfinite(x) for x in losses) and losses[1]<losses[0] and losses[3]<=losses[2]*1.1+.01 and candidate>base and not any(r["base"] and not r["candidate"] for r in rows)
    return {**{k:v for k,v in raw.items() if k not in ("base","candidate")},"baseline_correct":base,"candidate_correct":candidate,"holdout_total":len(hold),"details":rows,"status":"validated_candidate" if passed else "candidate_rejected","promoted":False}
def run():
    if not ready() or not MODEL_REPORT.is_file() or not CHECKS.is_file() or not sufficient(128*1024**2):return {"status":"unavailable"}
    proof=json.loads(CHECKS.read_text())
    valid={k for k,v in proof["result"].items() if v["status"]=="validated" and v["pairs"]==65536}
    if not valid:return {"status":"no_validated_languages"}
    g=gate_wait()
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    train,hold=curriculum(valid)
    script=SCRIPT.replace("max_tokens=40","max_tokens=12").replace("learning_rate=1e-4","learning_rate=5e-5")
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="tech-adapter-",dir=HOME) as t:
            out=Path(t)/"adapter.safetensors"
            r=subprocess.run([sys.executable,"-I","-B","-c",script,str(LM),str(CORE),str(MODELS/MODEL),str(out)],input=json.dumps({"train":train,"hold":hold}),cwd=t,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t},capture_output=True,text=True,timeout=240)
            if r.returncode:
                atomic(HOME/"mlx-technology-error.log",r.stderr[-8000:]);return {"status":"failed","exit_code":r.returncode}
            d=score(json.loads(r.stdout.splitlines()[-1]),hold)
            d.update({"model":MODEL,"revision":REV,"dataset_sha256":fingerprint(train,hold),"train_examples":len(train),"languages":sorted(valid),"excluded_languages":sorted(set(EXAMPLES)-valid),"teacher":"deterministic arithmetic; synthetic examples matched to exhaustive toolchain fixtures","observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"private_code_used":False,"automatic_execution":False,"adapter_persisted":False})
            # No production promotion or persistence of experimental weights.
            atomic(REPORT,json.dumps(d,indent=2)+"\n");return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);a=p.parse_args(argv)
    print(json.dumps(run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"},indent=2))
if __name__=="__main__":main()
