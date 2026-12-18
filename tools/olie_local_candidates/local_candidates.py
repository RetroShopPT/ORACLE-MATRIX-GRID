#!/usr/bin/env python3
"""Pinned local candidate intake; benchmark only after ORACLE heavy resource gate."""
import argparse, contextlib, fcntl, hashlib, json, math, os, re, sys, tempfile, subprocess
from pathlib import Path
CATALOG=Path(__file__).with_name("candidates.json")
FILES={"added_tokens.json","config.json","merges.txt","model.safetensors","model.safetensors.index.json","special_tokens_map.json","tokenizer.json","tokenizer_config.json","vocab.json"}
IDS={"Qwen2.5-Coder-0.5B-Instruct-4bit":"qwen2","Qwen3-0.6B-4bit":"qwen3"}
# Independent deterministic diagnostic; never used as a training dataset.
CASES=[
 ("arithmetic","Multiply 13 by 7.",str(13*7)),
 ("arithmetic","Calculate 125 minus 48.",str(125-48)),
 ("bitwise","Compute 29 XOR 12, in decimal.",str(29^12)),
 ("bitwise","Compute 25 AND 7, in decimal.",str(25&7)),
 ("bitwise","Compute 3 shifted left by 4, in decimal.",str(3<<4)),
 ("arm64","ARM64 W-register unsigned 32-bit addition: 4294967295 + 2, modulo 2^32, in decimal.",str((2**32-1+2)%2**32)),
 ("neon","An unsigned 8-bit SIMD lane adds 250 and 20 with wraparound. Give the decimal result.",str((250+20)%256)),
 ("neon","An unsigned 8-bit SIMD lane adds 250 and 20 with saturation. Give the decimal result.",str(min(255,250+20))),
 ("cpp","What is the decimal value of C++ uint16_t(65535 + 2)?",str((65535+2)%65536)),
 ("python","What is the value of Python len([2,4,8,16])?",str(len([2,4,8,16]))),
 ("hdl","For a four-bit unsigned HDL signal, what decimal value is binary 1011?",str(int("1011",2))),
 ("metal","For three threadgroups of eight threads each, how many threads in total?",str(3*8))]
def read_catalog(path=CATALOG):
    data=json.loads(path.read_text())
    if data.get("schema")!="olie.local-candidates.v1" or not isinstance(data.get("models"),list):raise ValueError("invalid catalog")
    out={}
    for m in data["models"]:
        if m["id"] not in IDS or m["id"] in out or m["family"]!=IDS[m["id"]] or m["license"]!="apache-2.0" or not re.fullmatch(r"[a-f0-9]{40}",m["revision"]):raise ValueError("unapproved identity")
        if set(m["files"])!=FILES:raise ValueError("unexpected file set")
        items={}
        for name, pair in m["files"].items():
            size,digest=pair
            if type(size) is not int or not 0<size<512*1024**2 or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",digest):raise ValueError("invalid file record")
            if name.endswith(".safetensors") and len(digest)!=64:raise ValueError("weights require SHA256")
            items[name]={"size":size,"hash":digest,"algorithm":"sha256" if len(digest)==64 else "git-blob-sha1"}
        total=sum(v["size"] for v in items.values())
        if total>512*1024**2:raise ValueError("candidate over budget")
        out[m["id"]]={**m,"repo":"mlx-community/"+m["id"],"files":items,"bytes":total}
    if set(out)!=set(IDS):raise ValueError("missing reviewed candidate")
    return out

def verify_file(p,item):
    if p.is_symlink() or not p.is_file() or p.stat().st_size!=item["size"]:raise ValueError("invalid file")
    h=hashlib.sha256() if item["algorithm"]=="sha256" else hashlib.sha1(f"blob {item['size']}\0".encode())
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024**2),b""):h.update(chunk)
    if h.hexdigest()!=item["hash"]:raise ValueError("file mismatch")

def assess(outputs):
    if not isinstance(outputs,list) or len(outputs)!=len(CASES):raise ValueError("incomplete diagnostic")
    rows=[]
    for (family,_,expected),raw in zip(CASES,outputs):
        if not isinstance(raw,str) or len(raw)>2048:raise ValueError("invalid output")
        ans=raw.strip()
        rows.append({"family":family,"passed":ans==expected,"numeric_format":bool(re.fullmatch(r"[0-9]+",ans))})
    return {"passed":sum(x["passed"] for x in rows),"total":len(rows),"rows":rows,"promoted":False,
            "note":"exact-answer diagnostic only; not code compilation or broad intelligence evaluation"}

def load_host(root):
    root=root.resolve(strict=True)
    for n in ("olie.py","mlx_runtime.py","mlx_lm_runtime.py","scheduler.py","orchestrator.py","olie_intelligence.py"):
        if not (root/n).is_file():raise ValueError("not a reviewed ORACLE checkout")
    sys.path.insert(0,str(root))
    from olie import guardian
    from mlx_runtime import HOME,sufficient
    from mlx_lm_runtime import ready, CORE, TARGET as LM
    from scheduler import bounded_run
    from orchestrator import ROOT,MIN_FREE_GIB,atomic
    from olie_intelligence import model_info
    if ROOT.resolve()!=root:raise ValueError("ORACLE root mismatch")
    return locals()

# Download-only profile: no model loading, training, compilation or code execution.
SWAP_REASON="Swap unavailable or above safe limit"
DOWNLOAD_SWAP_MAX_MIB=6144
DOWNLOAD_SWAP_GROWTH_MIB=128
def memory_pressure_level():
    try:
        return int(subprocess.check_output(["/usr/sbin/sysctl","-n","kern.memorystatus_vm_pressure_level"],timeout=3,text=True).strip())
    except (OSError,ValueError,subprocess.SubprocessError):return None
def download_gate(host,baseline=None):
    g=host["guardian"](False)
    reasons=[x for x in g["reasons"] if x!=SWAP_REASON]
    swap=g.get("host",{}).get("swap_used_mib")
    if not isinstance(swap,(float,int)) or isinstance(swap,bool) or not math.isfinite(swap) or not 0<=swap<DOWNLOAD_SWAP_MAX_MIB:
        reasons.append("Download swap ceiling or unavailable metric")
    elif baseline is not None and swap>baseline+DOWNLOAD_SWAP_GROWTH_MIB:
        reasons.append("Download swap growth limit")
    if memory_pressure_level()!=1:reasons.append("Memory pressure not normal or unknown")
    if not host["sufficient"](0):reasons.append("Disk budget unavailable")
    install=g.get("host",{}).get("model_install_policy")
    if not isinstance(install,dict) or not install.get("allowed"):
        reasons.extend(install.get("reasons",[]) if isinstance(install,dict) else ["New Mac model installation policy unavailable"])
        if not reasons:reasons.append("New model installation denied")
    return {"allowed":not reasons,"reasons":reasons,"swap_mib":swap,"scope":"download_only"}
def status(host,catalog):
    g=host["guardian"](True)
    base=host["HOME"]/"models"
    return {"runtime_validated":host["ready"](),"heavy_allowed":g["allowed"],"reasons":g["reasons"],"download_gate":download_gate(host),
            "models":[{"id":m["id"],"bytes":m["bytes"],"revision":m["revision"],"directory_present":(base/m["id"]).is_dir(),
                       "budget_sufficient":host["sufficient"](m["bytes"])} for m in catalog.values()],
            "external_inference":False,"automatic_promotion":False}
def install(host,m):
    st=status(host,{m["id"]:m})
    if not st["download_gate"]["allowed"] or not st["runtime_validated"]:return {"status":"deferred","reasons":st["download_gate"]["reasons"]}
    if not host["sufficient"](m["bytes"]):return {"status":"disk_gate"}
    root=host["ROOT"];home=host["HOME"];models=home/"models"
    if models.is_symlink() or not models.is_dir() or models.resolve()!=models:raise ValueError("unsafe model directory")
    target=models/m["id"]
    if target.exists() or target.is_symlink():return {"status":"existing_preserved"}
    baseline=st["download_gate"]["swap_mib"]
    def gate():return download_gate(host,baseline)["allowed"]
    with (root/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not gate() or not host["sufficient"](m["bytes"]):return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="olie-candidate-",suffix=".noindex",dir=models) as d:
            stage=Path(d)/"model";stage.mkdir()
            for name,item in sorted(m["files"].items(),key=lambda x:x[1]["size"]):
                if not gate() or not host["sufficient"](item["size"]):return {"status":"deferred"}
                p=stage/name
                url="https://huggingface.co/"+m["repo"]+"/resolve/"+m["revision"]+"/"+name
                r=host["bounded_run"](["/usr/bin/curl","-fsSL","--proto","=https","--proto-redir","=https","--max-time","300","--limit-rate","8M","--max-filesize",str(item["size"]),"-o",str(p),url],root,Path(d)/"download.log",310,cap=16384,disk_floor=host["MIN_FREE_GIB"],resource_check=gate)
                if r["exit_code"]!=0:return {"status":"download_stopped","exit_code":r["exit_code"]}
                verify_file(p,item)
            cfg=host["model_info"](stage)
            if cfg["status"]!="candidate_metadata_only" or cfg["model_type"]!=m["family"] or cfg["bits"]!=4:raise ValueError("model metadata rejected")
            if not gate() or target.exists() or target.is_symlink():return {"status":"deferred"}
            stage.rename(target)
    result={"status":"downloaded_verified_not_benchmarked","model":m["id"],"revision":m["revision"],"bytes":m["bytes"],"promoted":False}
    host["atomic"](home/("candidate-"+m["id"]+".json"),json.dumps(result,indent=2)+"\n")
    return result

BENCH_SCRIPT = r"""
import os,sys,json,time
os.environ.update({"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":sys.argv[4],"XDG_CACHE_HOME":sys.argv[4]})
for name in ("OPENAI_API_KEY","ANTHROPIC_API_KEY","GEMINI_API_KEY","HF_TOKEN"):os.environ.pop(name,None)
sys.path[:0]=sys.argv[1:3]
import mlx.core as mx
from mlx_lm import load,stream_generate
from mlx_lm.sample_utils import make_sampler
mx.set_default_device(mx.gpu)
t=time.monotonic();model,tok=load(sys.argv[3],tokenizer_config={"trust_remote_code":False});load_ms=(time.monotonic()-t)*1000
cases=json.load(open(sys.argv[5]));outputs=[];metrics=[]
for prompt in cases:
    kwargs={"enable_thinking":False} if sys.argv[6]=="qwen3" else {}
    p=tok.apply_chat_template([{"role":"user","content":prompt+" Reply with only the decimal integer."}],tokenize=False,add_generation_prompt=True,**kwargs)
    text="";first=None;last=None;t=time.monotonic()
    for x in stream_generate(model,tok,prompt=p,max_tokens=16,sampler=make_sampler(temp=0.0)):
        if first is None:first=(time.monotonic()-t)*1000
        text+=x.text;last=x
    outputs.append(text);metrics.append({"first_token_ms":first,"tokens":last.generation_tokens if last else 0,"tokens_per_second":last.generation_tps if last else None,"peak_memory_gb":last.peak_memory if last else None})
print(json.dumps({"outputs":outputs,"metrics":metrics,"load_ms":load_ms}))
"""
def benchmark(host,m):
    st=status(host,{m["id"]:m})
    if not st["heavy_allowed"] or not st["runtime_validated"]:return {"status":"deferred","reasons":st["reasons"]}
    root=host["ROOT"];home=host["HOME"];target=home/"models"/m["id"]
    if target.is_symlink() or not target.is_dir():return {"status":"model_not_installed"}
    def gate():return host["guardian"](True)["allowed"] and host["sufficient"](0)
    with (root/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not gate():return {"status":"deferred"}
        for n,item in m["files"].items():verify_file(target/n,item)
        cfg=host["model_info"](target)
        if cfg["status"]!="candidate_metadata_only" or cfg["model_type"]!=m["family"] or cfg["bits"]!=4:raise ValueError("model rejected")
        with tempfile.TemporaryDirectory(prefix="olie-candidate-bench-",dir=home) as d:
            work=Path(d);data=work/"cases.json";log=work/"benchmark.log";data.write_text(json.dumps([row[1] for row in CASES]))
            r=host["bounded_run"]([sys.executable,"-I","-B","-c",BENCH_SCRIPT,str(host["LM"]),str(host["CORE"]),str(target),d,str(data),m["family"]],root,log,180,cap=128*1024,disk_floor=host["MIN_FREE_GIB"],resource_check=gate)
            if r["exit_code"]!=0 or r["log_truncated"]:return {"status":"benchmark_stopped","exit_code":r["exit_code"]}
            raw=json.loads(log.read_text().splitlines()[-1])
            report=assess(raw["outputs"])
            report.update({"status":"diagnostic_measured","model":m["id"],"revision":m["revision"],"metrics":raw["metrics"],"load_ms":raw["load_ms"],"offline":True,"promoted":False})
            if host["sufficient"](0):host["atomic"](home/("candidate-bench-"+m["id"]+".json"),json.dumps(report,indent=2)+"\n")
            return report

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["catalog","status","install","benchmark"]);p.add_argument("--oracle-root",type=Path);p.add_argument("--model",choices=sorted(IDS));a=p.parse_args()
    catalog=read_catalog()
    if a.command=="catalog":out={"models":[{k:v for k,v in m.items() if k!="files"} for m in catalog.values()]}
    else:
        if not a.oracle_root:p.error("--oracle-root required")
        host=load_host(a.oracle_root)
        if a.command in ("install","benchmark") and not a.model:p.error("--model required")
        out=status(host,catalog) if a.command=="status" else install(host,catalog[a.model]) if a.command=="install" else benchmark(host,catalog[a.model])
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
