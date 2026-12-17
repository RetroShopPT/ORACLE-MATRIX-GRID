"""Bounded local QLoRA programming specialization with behavioral holdout checks."""
import argparse, datetime as dt, fcntl, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
from code_curriculum import curriculum,fingerprint,check,challenge
from mlx_model import MODEL, MODELS, REV, REPORT as MODEL_REPORT
from mlx_lm_runtime import ready, gate_wait, CORE, TARGET as LM
from mlx_runtime import HOME, sufficient
from olie import guardian
from orchestrator import ROOT, atomic
REPORT=HOME/"mlx-programming.json"
SCRIPT="""import sys,json,time,math
sys.path[:0]=sys.argv[1:3]
import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as opt
from mlx.utils import tree_flatten
from mlx_lm import load,generate
from mlx_lm.tuner.utils import linear_to_lora_layers
mx.set_default_device(mx.gpu);mx.random.seed(23)
if hasattr(mx,'set_memory_limit'):mx.set_memory_limit(4*1024**3)
data=json.load(sys.stdin);m,tok=load(sys.argv[3],tokenizer_config={'trust_remote_code':False})
def prompt(r):return tok.apply_chat_template([{'role':'user','content':r['prompt']}],tokenize=False,add_generation_prompt=True)
def responses():return [generate(m,tok,prompt=prompt(r),max_tokens=40,verbose=False) for r in data['hold']]
base=responses()
m.freeze();linear_to_lora_layers(m,2,{'rank':4,'scale':4.,'dropout':0.,'keys':['self_attn.q_proj','self_attn.v_proj']})
trainable=tree_flatten(m.trainable_parameters());assert trainable and all('lora_a' in k or 'lora_b' in k for k,v in trainable)
def encode(r):
 p=tok.encode(prompt(r));a=tok.encode(r['answer'],add_special_tokens=False)
 assert p and a and len(p)+len(a)<256
 return mx.array([p+a]),len(p)
tr=[encode(x) for x in data['train']];va=[encode(x) for x in data['hold']]
def loss(model,example):
 ids,n=example
 return nn.losses.cross_entropy(model(ids[:,:-1])[:,n-1:,:],ids[:,n:],reduction='mean')
def mean(examples):return sum(loss(m,x).item() for x in examples)/len(examples)
before=mean(tr);held_before=mean(va);o=opt.Adam(learning_rate=1e-4);g=nn.value_and_grad(m,loss);t=time.monotonic()
for i in range(24):
 _,gr=g(m,tr[i%len(tr)]);o.update(m,gr);mx.eval(m.trainable_parameters(),o.state)
after=mean(tr);held_after=mean(va);candidate=responses()
mx.save_safetensors(sys.argv[4],dict(tree_flatten(m.trainable_parameters())))
print(json.dumps({'base':base,'candidate':candidate,'initial_loss':before,'final_loss':after,'heldout_initial_loss':held_before,'heldout_final_loss':held_after,'trainable_parameters':sum(v.size for k,v in trainable),'steps':24,'rank':4,'layers':2,'elapsed_ms':(time.monotonic()-t)*1000,'peak_memory_gb':mx.get_peak_memory()/1e9}))
"""
def score(raw,hold):
    if len(raw["base"])!=len(hold) or len(raw["candidate"])!=len(hold):raise ValueError("Missing predictions")
    rows=[{"family":r["family"],"base":check(b,r["answer"]),"candidate":check(c,r["answer"])} for r,b,c in zip(hold,raw["base"],raw["candidate"])]
    base=sum(r["base"] for r in rows);candidate=sum(r["candidate"] for r in rows)
    # No automatic adoption; even a reproducible improvement is only a candidate.
    import math
    losses=[raw[x] for x in ("initial_loss","final_loss","heldout_initial_loss","heldout_final_loss")]
    passed=all(math.isfinite(x) for x in losses) and losses[1]<losses[0] and losses[3]<=losses[2]*1.1+.01 and candidate>=base and not any(r["base"] and not r["candidate"] for r in rows)
    return {**{k:v for k,v in raw.items() if k not in ("base","candidate")},"baseline_correct":base,"candidate_correct":candidate,"holdout_total":len(hold),"details":rows,"status":"validated_candidate" if passed else "candidate_rejected","promoted":False}
def run(conservative=False):
    if not ready() or not MODEL_REPORT.is_file() or not sufficient(128*1024**2):return {"status":"unavailable"}
    g=gate_wait()
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    train,hold=curriculum()
    if conservative:hold=hold+challenge()
    report=HOME/"mlx-programming-conservative.json" if conservative else REPORT
    script=SCRIPT.replace("learning_rate=1e-4","learning_rate=5e-5") if conservative else SCRIPT
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="code-adapter-",dir=HOME) as t:
            out=Path(t)/"adapter.safetensors"
            r=subprocess.run([sys.executable,"-I","-B","-c",script,str(LM),str(CORE),str(MODELS/MODEL),str(out)],input=json.dumps({"train":train,"hold":hold}),cwd=t,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t},capture_output=True,text=True,timeout=240)
            if r.returncode:
                atomic(HOME/"mlx-programming-error.log",r.stderr[-8000:]);return {"status":"failed","exit_code":r.returncode}
            d=score(json.loads(r.stdout.splitlines()[-1]),hold);d.update({"model":MODEL,"revision":REV,"dataset_sha256":fingerprint(train,hold),"train_examples":len(train),"teacher":"ChatGPT-designed synthetic exercises; deterministic restricted AST interpreter","observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"private_code_used":False,"automatic_execution":False,"variant":"conservative" if conservative else "initial","holdout_note":"First eight previously observed development cases; final eight fresh challenge cases" if conservative else "Initial synthetic holdout"})
            if d["status"]=="validated_candidate" and out.is_file() and out.stat().st_size<16*1024**2 and sufficient(0):
                name=hashlib.sha256(out.read_bytes()).hexdigest();dest=HOME/"experimental-adapters";dest.mkdir(exist_ok=True)
                path=dest/(name+".safetensors")
                if not path.exists():out.rename(path)
                d["adapter_sha256"]=name
            atomic(report,json.dumps(d,indent=2)+"\n");return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);p.add_argument("--drive",type=Path);p.add_argument("--conservative",action="store_true");a=p.parse_args(argv)
    report=HOME/"mlx-programming-conservative.json" if a.conservative else REPORT
    d=run(a.conservative) if a.command=="run" else json.loads(report.read_text()) if report.is_file() else {"status":"not_observed"}
    if a.drive:
        x=a.drive.expanduser()
        if x.name!="XTREME Development Orchestrator" or not x.is_dir() or not sufficient(0):raise ValueError("Dedicated Drive folder required")
        atomic(x/("MLX-PROGRAMMING-CONSERVATIVE.md" if a.conservative else "MLX-PROGRAMMING.md"),"# ORACLE programming specialization\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
