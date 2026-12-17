"""Install explicitly requested pinned MLX-LM wheels into an isolated overlay."""
import argparse, datetime as dt, fcntl, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.parse import urlparse
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
from pip._vendor.packaging.tags import sys_tags
from mlx_lm_plan import fetch, VERSION
from mlx_runtime import HOME, TARGET as CORE, sufficient, available_bytes, verify_wheel, compatible, BUFFER
from orchestrator import ROOT, atomic, MIN_FREE_GIB, GIB
from scheduler import bounded_run
from olie import guardian
TARGET=HOME/"mlx-lm-runtime"
REPORT=HOME/"mlx-lm-install.json"
def ready():
    try:return bool(TARGET.is_dir() and not TARGET.is_symlink() and (TARGET/"mlx_lm"/"__init__.py").is_file() and json.loads(REPORT.read_text()).get("status")=="validated")
    except (OSError,ValueError):return False
def metadata(name,item):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*",name) or not re.fullmatch(r"[a-zA-Z0-9.!+_-]+",item["version"]):raise ValueError("Invalid package identity")
    d=fetch("https://pypi.org/pypi/"+name+"/"+item["version"]+"/json")
    if d["info"]["version"]!=item["version"]:raise ValueError("Version mismatch")
    matches=[f for f in d["urls"] if f["filename"]==item["wheel"]]
    if len(matches)!=1:raise ValueError("Wheel missing")
    f=matches[0]; n,v,_,tags=parse_wheel_filename(f["filename"]); u=urlparse(f["url"])
    if n!=canonicalize_name(name) or str(v)!=item["version"] or not tags&set(sys_tags()):raise ValueError("Wheel tag or identity mismatch")
    if u.scheme!="https" or u.hostname!="files.pythonhosted.org" or u.username or u.password or f.get("yanked"):raise ValueError("Invalid source")
    if f["size"]!=item["compressed_bytes"] or not 0<f["size"]<128*1024**2 or f["digests"]["sha256"]!=item["sha256"] or not re.fullmatch(r"[0-9a-f]{64}",item["sha256"]):raise ValueError("Manifest mismatch")
    return {"package":name,"filename":f["filename"],"bytes":f["size"],"sha256":item["sha256"],"url":f["url"]}
def smoke(target):
    code="""import sys,json,importlib.metadata as md
sys.path[:0]=sys.argv[1:3]
import mlx.core as mx
import mlx_lm
from mlx_lm import load,generate
from mlx_lm.models.llama import Model,ModelArgs
args=ModelArgs(model_type='llama',hidden_size=32,num_hidden_layers=1,intermediate_size=64,num_attention_heads=4,rms_norm_eps=1e-5,vocab_size=32,num_key_value_heads=2)
m=Model(args)
mx.set_default_device(mx.gpu)
y=m(mx.array([[1,2,3]]));mx.eval(y)
assert list(y.shape)==[1,3,32] and mx.all(mx.isfinite(y)).item()
print(json.dumps({'mlx_lm':md.version('mlx-lm'),'mlx':md.version('mlx'),'shape':list(y.shape),'finite':True,'device':'gpu','synthetic_random_weights':True}))
"""
    with tempfile.TemporaryDirectory(prefix="mlx-lm-smoke-",dir=HOME) as t:
        env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","HF_HOME":t,"XDG_CACHE_HOME":t}
        # bounded subprocess, no output files outside ORACLE; import creates no bytecode.
        r=subprocess.run([sys.executable,"-I","-B","-c",code,str(target),str(CORE)],cwd=t,env=env,capture_output=True,text=True,timeout=60)
        if r.returncode:
            atomic(HOME/"mlx-lm-smoke-error.log",r.stderr[-8000:])
            raise ValueError("Smoke test failed")
        return json.loads(r.stdout.splitlines()[-1])
def merge(src,dst):
    if src.is_symlink() or dst.is_symlink():raise ValueError("Symlink in staged installation")
    if not dst.exists():src.rename(dst);return
    if not src.is_dir() or not dst.is_dir():raise ValueError("Wheel collision: "+dst.name)
    for child in src.iterdir():merge(child,dst/child.name)
    src.rmdir()
def gate_wait(seconds=180):
    deadline=time.monotonic()+seconds
    while True:
        g=guardian(True)
        if g["allowed"]:return g
        if not set(g["reasons"])<={"CPU load at least 50% of cores","CPU load above 80% of logical cores"} or time.monotonic()>=deadline:return g
        time.sleep(8)
def install():
    if TARGET.exists() or TARGET.is_symlink():return {"status":"existing_runtime_preserved","validated":ready()}
    if not compatible() or not CORE.is_dir() or CORE.is_symlink():return {"status":"core_or_platform_missing"}
    g=gate_wait()
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    plan=json.loads((HOME/"mlx-lm-plan.json").read_text())["dependency_candidates"]
    packages=plan["packages"]
    if not plan["complete_candidate"] or plan["conflicts"] or not 1<=len(packages)<=50 or packages["mlx-lm"]["version"]!=VERSION or any(x in packages for x in ("mlx","mlx-metal")):return {"status":"invalid_plan"}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not gate_wait()["allowed"]:return {"status":"deferred"}
        items=[metadata(n,p) for n,p in packages.items()]
        if not sufficient(sum(x["bytes"] for x in items)):return {"status":"insufficient_download_budget"}
        with tempfile.TemporaryDirectory(prefix="mlx-lm-install-",suffix=".noindex",dir=HOME) as t:
            tmp=Path(t); wheels=[]; expanded=0
            for item in items:
                if not sufficient(item["bytes"]):return {"status":"deferred_download_budget","package":item["package"]}
                g=gate_wait()
                if not g["allowed"]:return {"status":"deferred","package":item["package"],"reasons":g["reasons"]}
                p=tmp/item["filename"]
                r=bounded_run(["/usr/bin/curl","-fsS","--max-time","60","--max-filesize",str(item["bytes"]),"-o",str(p),item["url"]],ROOT,HOME/"mlx-lm-download.log",65,disk_floor=MIN_FREE_GIB)
                if r["exit_code"]!=0:return {"status":"download_failed","package":item["package"]}
                size=verify_wheel(p,item);expanded+=size;wheels.append((p,size))
            # Stage one wheel at a time: its own extraction and pip copy both
            # fit within the unchanged buffer. No existing runtime is modified.
            if not sufficient(expanded):return {"status":"insufficient_final_budget","expanded_bytes":expanded}
            stage=tmp/"runtime";stage.mkdir()
            batches=[]
            for wheel,size in sorted(wheels,key=lambda x:x[1],reverse=True):
                if not batches or sum(x[1] for x in batches[-1])+size>32*1024**2:batches.append([])
                batches[-1].append((wheel,size))
            for batch in batches:
                size=sum(x[1] for x in batch); paths=[str(x[0]) for x in batch]
                if not sufficient(2*size):return {"status":"deferred_install_budget","batch":len(batch),"headroom_bytes":available_bytes()}
                g=gate_wait()
                if not g["allowed"]:return {"status":"deferred","batch":len(batch),"reasons":g["reasons"]}
                one=tmp/"one"
                r=bounded_run([sys.executable,"-m","pip","install","--disable-pip-version-check","--no-index","--no-deps","--no-cache-dir","--no-compile","--target",str(one),*paths],ROOT,HOME/"mlx-lm-install.log",120,disk_floor=MIN_FREE_GIB)
                if r["exit_code"]!=0:return {"status":"install_failed","batch":len(batch)}
                merge(one,stage)
                for wheel,_ in batch:wheel.unlink()
            if not sufficient(0) or not gate_wait()["allowed"]:return {"status":"deferred_after_install"}
            try:proof=smoke(stage)
            except (ValueError,subprocess.SubprocessError):return {"status":"smoke_failed"}
            if not sufficient(0) or not gate_wait()["allowed"]:return {"status":"deferred_after_smoke"}
            stage.rename(TARGET)
        return {"status":"validated","version":VERSION,"runtime_path":"state/olie/mlx-lm-runtime","packages":len(items),"expanded_bytes":expanded,"proof":proof,"wheels":[{k:v for k,v in x.items() if k!="url"} for x in items],"free_gib":round(shutil.disk_usage(HOME).free/GIB,3),"model_weights_downloaded":False,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()}
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["install","status"]);p.add_argument("--drive",type=Path);a=p.parse_args(argv)
    if a.command=="install":
        out=install()
        atomic(HOME/"mlx-lm-install-attempt.json",json.dumps(out,indent=2)+"\n")
        if out["status"]=="validated":atomic(REPORT,json.dumps(out,indent=2)+"\n")
    else:out=json.loads(REPORT.read_text()) if ready() else {"status":"not_validated","attempt":json.loads((HOME/"mlx-lm-install-attempt.json").read_text()) if (HOME/"mlx-lm-install-attempt.json").is_file() else None}
    if a.drive:
        d=a.drive.expanduser()
        if d.name!="XTREME Development Orchestrator" or not d.is_dir() or not sufficient(0):raise ValueError("Dedicated Drive folder and disk budget required")
        atomic(d/"MLX-LM-RUNTIME.md","# ORACLE MLX-LM Runtime\n\n"+json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
