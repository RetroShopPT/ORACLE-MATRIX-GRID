"""Approved pinned public model download, digest verification and offline generation."""
import argparse, datetime as dt, fcntl, hashlib, json, os, re, subprocess, sys, tempfile
from pathlib import Path
from mlx_lm_runtime import ready, gate_wait, CORE, TARGET as LM
from mlx_lm_plan import fetch
from mlx_runtime import HOME, sufficient
from orchestrator import ROOT, atomic, MIN_FREE_GIB
from scheduler import bounded_run
from olie import guardian
from resource_policy import MAC_MODEL_RESERVE_GIB, local_policy, model_install_admission
import shutil
from olie_intelligence import model_info
MODEL="Qwen2.5-Coder-1.5B-Instruct-4bit"
REPO="mlx-community/"+MODEL
REV="b3252a2f97102b1fb1571fec2c9b27219a8536be"
FILES={"added_tokens.json","config.json","merges.txt","model.safetensors","model.safetensors.index.json","special_tokens_map.json","tokenizer.json","tokenizer_config.json","vocab.json"}
MODELS=HOME/"models";REPORT=HOME/"mlx-model.json"
def manifest():
    d=fetch("https://huggingface.co/api/models/"+REPO+"/revision/"+REV+"?blobs=true")
    if d.get("sha")!=REV or d.get("cardData",{}).get("license")!="apache-2.0":raise ValueError("Revision or license mismatch")
    items={}
    for x in d["siblings"]:
        name=x["rfilename"]
        if name not in FILES:continue
        n=x.get("size"); lfs=x.get("lfs")
        digest=lfs.get("sha256") if lfs else x.get("blobId")
        if not isinstance(n,int) or not 0<n<2*1024**3 or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}" if lfs else r"[a-f0-9]{40}",digest):raise ValueError("Invalid file metadata")
        items[name]={"size":n,"hash":digest,"algorithm":"sha256" if lfs else "git-blob-sha1"}
    if set(items)!=FILES:raise ValueError("Missing required files")
    return items
def verify(p,item):
    if p.stat().st_size!=item["size"]:raise ValueError("Size mismatch")
    h=hashlib.sha256() if item["algorithm"]=="sha256" else hashlib.sha1(f"blob {item['size']}\0".encode())
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):h.update(chunk)
    if h.hexdigest()!=item["hash"]:raise ValueError("File digest mismatch: "+p.name)
def download():
    if not ready():return {"status":"runtime_missing"}
    target=MODELS/MODEL
    if target.exists() or target.is_symlink():return {"status":"existing_preserved"}
    admission=model_install_admission(shutil.disk_usage(ROOT).free,local_policy())
    if not admission["allowed"]:return {"status":"deferred","reasons":admission["reasons"]}
    g=gate_wait()
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    if MODELS.exists() and (MODELS.is_symlink() or MODELS.resolve()!=MODELS):raise ValueError("Model root unsafe")
    MODELS.mkdir(exist_ok=True)
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        entries=manifest();total=sum(x["size"] for x in entries.values())
        if not sufficient(total) or shutil.disk_usage(ROOT).free-total<MAC_MODEL_RESERVE_GIB*1024**3:return {"status":"insufficient_disk","bytes":total}
        with tempfile.TemporaryDirectory(prefix="model-stage-",suffix=".noindex",dir=MODELS) as t:
            stage=Path(t)/"model";stage.mkdir()
            for name,item in sorted(entries.items(),key=lambda x:x[1]["size"]):
                if not sufficient(item["size"]) or not gate_wait()["allowed"]:return {"status":"deferred","file":name}
                p=stage/name
                r=bounded_run(["/usr/bin/curl","-fsSL","--proto","=https","--proto-redir","=https","--max-time","300","--max-filesize",str(item["size"]),"-o",str(p),"https://huggingface.co/"+REPO+"/resolve/"+REV+"/"+name],ROOT,HOME/"mlx-model-download.log",310,disk_floor=MAC_MODEL_RESERVE_GIB,resource_check=lambda: local_policy()["allowed"])
                if r["exit_code"]!=0:return {"status":"download_failed","file":name,"exit_code":r["exit_code"]}
                verify(p,item)
            if model_info(stage)["status"]!="candidate_metadata_only":raise ValueError("Rejected model metadata")
            if not sufficient(0):return {"status":"deferred"}
            stage.rename(target)
        d={"status":"downloaded_verified","model":MODEL,"repo":REPO,"revision":REV,"license":"apache-2.0","bytes":total,"files":entries,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()}
        atomic(REPORT,json.dumps(d,indent=2)+"\n");return d
def benchmark():
    if not ready() or not REPORT.is_file():return {"status":"missing"}
    g=guardian(True)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    target=MODELS/MODEL
    if model_info(target)["status"]!="candidate_metadata_only":return {"status":"invalid_model"}
    code="""import sys,json,time
sys.path[:0]=sys.argv[1:3]
import mlx.core as mx
from mlx_lm import load,stream_generate
mx.set_default_device(mx.gpu)
t=time.monotonic();m,tok=load(sys.argv[3],tokenizer_config={'trust_remote_code':False});load_ms=(time.monotonic()-t)*1000
results=[]
for prompt,expected in [('Reply with only the result of 17 + 25.','42'),('In Python, what is len([1, 2, 3])? Reply with only the number.','3')]:
 p=tok.apply_chat_template([{'role':'user','content':prompt}],tokenize=False,add_generation_prompt=True)
 text='';last=None
 for x in stream_generate(m,tok,prompt=p,max_tokens=16):
  text+=x.text;last=x
 results.append({'output':text.strip(),'expected':expected,'passed':text.strip()==expected,'tokens':last.generation_tokens if last else 0,'tokens_per_second':last.generation_tps if last else None,'peak_memory_gb':last.peak_memory if last else None})
print(json.dumps({'load_ms':load_ms,'results':results,'device':'gpu','offline':True}))
"""
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="model-bench-",dir=HOME) as t:
            r=subprocess.run([sys.executable,"-I","-B","-c",code,str(LM),str(CORE),str(target)],cwd=t,env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t},capture_output=True,text=True,timeout=120)
        if r.returncode:
            atomic(HOME/"mlx-model-benchmark-error.log",r.stderr[-8000:]);return {"status":"failed","exit_code":r.returncode}
        proof=json.loads(r.stdout.splitlines()[-1]);proof["status"]="validated" if all(x["passed"] for x in proof["results"]) else "partial";proof["model"]=MODEL;proof["revision"]=REV
        atomic(HOME/"mlx-model-benchmark.json",json.dumps(proof,indent=2)+"\n");return proof
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["download","benchmark","status"]);p.add_argument("--drive",type=Path);a=p.parse_args(argv)
    d=download() if a.command=="download" else benchmark() if a.command=="benchmark" else {"model":json.loads(REPORT.read_text()) if REPORT.is_file() else None,"benchmark":json.loads((HOME/"mlx-model-benchmark.json").read_text()) if (HOME/"mlx-model-benchmark.json").is_file() else None}
    if a.drive:
        x=a.drive.expanduser()
        if x.name!="XTREME Development Orchestrator" or not x.is_dir() or not sufficient(0):raise ValueError("Dedicated Drive folder required")
        atomic(x/"MLX-MODEL.md","# ORACLE local model\n\n"+json.dumps(d,indent=2)+"\n")
    print(json.dumps(d,indent=2))
if __name__=="__main__":main()
