"""Explicit, isolated MLX core installation with verified wheels and disk budget."""
import argparse, datetime as dt, fcntl, hashlib, json, os, platform, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from urllib.parse import urlparse
from orchestrator import ROOT, atomic, GIB, MIN_FREE_GIB
from scheduler import bounded_run,disk_floor_ok
from olie import guardian
HOME=ROOT/"state"/"olie";TARGET=HOME/"mlx-runtime"
VERSION="0.32.5";MIB=1024**2;BUFFER=96*MIB
PACKAGES={
 "mlx":f"mlx-{VERSION}-cp315-cp315-macosx_14_0_arm64.whl",
 "mlx-metal":f"mlx_metal-{VERSION}-py3-none-macosx_14_0_arm64.whl"}
PINNED_HASHES={"mlx":"60a68127fe8aabca3b2b3b470b4364bcf09aca7c665ea058d9175337a28e11e9","mlx-metal":"c662c3543b9c5da2cbe121269cdf099d14447a48dac2d4d3e96965df3629c787"}
def available_bytes(path=HOME):
    return min(shutil.disk_usage(path if path.is_dir() else ROOT).free,shutil.disk_usage(Path.home()).free)-MIN_FREE_GIB*GIB
def sufficient(required,path=HOME):return available_bytes(path)>=required+BUFFER
def compatible():
    return platform.machine()=="arm64" and sys.version_info[:2]==(3,15) and platform.mac_ver()[0].split(".")[0]=="27" and not bool(__import__("sysconfig").get_config_var("Py_GIL_DISABLED"))
def metadata(package):
    raw=subprocess.check_output(["/usr/bin/curl","-fsS","--max-time","15","--max-filesize","2097152",f"https://pypi.org/pypi/{package}/{VERSION}/json"],timeout=20)
    obj=json.loads(raw)
    if obj["info"]["version"]!=VERSION:raise ValueError("Unexpected package version")
    matches=[f for f in obj["urls"] if f["filename"]==PACKAGES[package]]
    if len(matches)!=1:raise ValueError("Compatible pinned wheel not found")
    f=matches[0];u=urlparse(f["url"])
    if u.scheme!="https" or u.hostname!="files.pythonhosted.org" or u.username or u.password or not 0<f["size"]<128*MIB or f.get("yanked"):raise ValueError("Invalid wheel metadata")
    checksum=f["digests"]["sha256"]
    if checksum!=PINNED_HASHES[package]:raise ValueError("Invalid hash")
    return {"package":package,"filename":f["filename"],"bytes":f["size"],"sha256":checksum,"url":f["url"]}
def verify_wheel(path,item):
    if path.stat().st_size!=item["bytes"]:raise ValueError("Wheel size mismatch")
    with path.open("rb") as f:
        actual=hashlib.file_digest(f,"sha256").hexdigest()
    if actual!=item["sha256"]:raise ValueError("Wheel hash mismatch")
    with zipfile.ZipFile(path) as z:
        records=z.infolist()
        if len(records)>10000:raise ValueError("Too many wheel entries")
        for r in records:
            name=Path(r.filename)
            if name.is_absolute() or ".." in name.parts:raise ValueError("Unsafe wheel entry")
        size=sum(r.file_size for r in records)
        if size>512*MIB:raise ValueError("Oversized wheel contents")
    return size
def plan():
    return {"runtime_installed":TARGET.is_dir() and not TARGET.is_symlink(),"compatible_pinned_platform":compatible(),"free_headroom_bytes":available_bytes(),"buffer_bytes":BUFFER,
            "version":VERSION,"runtime_only":True,"model_weights_downloaded":False,"mlx_lm_installed":__import__("mlx_lm_runtime").ready(),
            "note":"Explicit install only; pinned macOS 14+ ARM64 (validated host macOS 27) CPython 3.15 wheels. No global installation."}
def install():
    if TARGET.exists() or TARGET.is_symlink():return {"status":"existing_runtime_preserved"}
    if not compatible():return {"status":"incompatible_platform"}
    g=guardian(True)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        items=[metadata(p) for p in PACKAGES]
        if not sufficient(sum(x["bytes"] for x in items)):return {"status":"insufficient_download_budget"}
        with tempfile.TemporaryDirectory(prefix="mlx-install-",dir=HOME) as t:
            tmp=Path(t);wheels=[];expanded=0
            for item in items:
                if not sufficient(item["bytes"]) or not guardian(True)["allowed"]:return {"status":"deferred"}
                p=tmp/item["filename"]
                r=bounded_run(["/usr/bin/curl","-fsS","--max-time","60","--max-filesize",str(item["bytes"]),"-o",str(p),item["url"]],ROOT,HOME/"mlx-download.log",65,disk_floor=MIN_FREE_GIB)
                if r["exit_code"]!=0:return {"status":"download_failed","package":item["package"]}
                expanded+=verify_wheel(p,item);wheels.append(str(p))
            # pip staging can temporarily duplicate extracted files. Reserve
            # twice the uncompressed size, plus a separate safety buffer.
            if not sufficient(2*expanded):return {"status":"insufficient_install_budget","expanded_bytes":expanded,"headroom_bytes":available_bytes()}
            stage=tmp/"runtime"
            cmd=[sys.executable,"-m","pip","install","--disable-pip-version-check","--no-index","--no-deps","--no-cache-dir","--no-compile","--target",str(stage),*wheels]
            if not guardian(True)["allowed"]:return {"status":"deferred"}
            r=bounded_run(cmd,ROOT,HOME/"mlx-install.log",90,disk_floor=MIN_FREE_GIB)
            if r["exit_code"]!=0:return {"status":"install_failed"}
            if not sufficient(0) or not guardian(True)["allowed"]:return {"status":"deferred_after_install"}
            stage.rename(TARGET)
        result={"status":"installed","version":VERSION,"runtime_path":"state/olie/mlx-runtime","expanded_bytes":expanded,
                "wheels":[{k:v for k,v in x.items() if k!="url"} for x in items],"free_gib":round(shutil.disk_usage(HOME).free/GIB,3),
                "observed_at":dt.datetime.now(dt.timezone.utc).isoformat(),"mlx_lm_installed":False,"model_weights_downloaded":False}
        atomic(HOME/"mlx-install.json",json.dumps(result,indent=2)+"\n")
        return result
def benchmark():
    if not TARGET.is_dir() or TARGET.is_symlink():return {"status":"runtime_missing"}
    g=guardian(True)
    if not g["allowed"]:return {"status":"deferred","reasons":g["reasons"]}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        script="""import sys,json,time
sys.path.insert(0,sys.argv[1])
import mlx.core as mx
results=[]
for name,dev in [('cpu',mx.cpu),('gpu',mx.gpu)]:
 try:
  mx.set_default_device(dev)
  x=mx.array([1.,2.,3.,4.]);y=2*x+1
  p=mx.array([0.,0.])
  def loss(p):return mx.mean((p[0]*x+p[1]-y)**2)
  initial=loss(p).item();t=time.monotonic()
  for _ in range(500):
   _,g=mx.value_and_grad(loss)(p);p=p-0.03*g;mx.eval(p)
  final=loss(p).item();a=p.tolist()
  results.append({'device':name,'initial_loss':initial,'final_loss':final,'parameters':a,'elapsed_ms':round((time.monotonic()-t)*1000,3),'passed':final<0.0001 and abs(a[0]-2)<0.02 and abs(a[1]-1)<0.03})
 except Exception as e:results.append({'device':name,'passed':False,'error_type':type(e).__name__})
print(json.dumps({'version':getattr(mx,'__version__','unknown'),'results':results,'synthetic':True}))
"""
        r=bounded_run([sys.executable,"-I","-c",script,str(TARGET)],ROOT,HOME/"mlx-benchmark.log",60,disk_floor=MIN_FREE_GIB)
        if r["exit_code"]!=0:return {"status":"benchmark_failed","exit_code":r["exit_code"]}
        data=json.loads((HOME/"mlx-benchmark.log").read_text().splitlines()[-1])
        data["status"]="validated" if [x["device"] for x in data["results"]]==["cpu","gpu"] and all(x["passed"] for x in data["results"]) else "partial";data["observed_at"]=dt.datetime.now(dt.timezone.utc).isoformat()
        atomic(HOME/"mlx-benchmark.json",json.dumps(data,indent=2)+"\n")
        return data
def status():
    base=plan()
    for name in ("mlx-install.json","mlx-benchmark.json","mlx-install-attempt.json"):
        p=HOME/name
        if p.is_file():base[name]=json.loads(p.read_text())
    return base
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="cmd",required=True)
    for n in ("status","install","benchmark"):s.add_parser(n)
    x=s.add_parser("export");x.add_argument("--drive",required=True,type=Path)
    a=p.parse_args(argv)
    if a.cmd=="install":
        out=install()
        atomic(HOME/"mlx-install-attempt.json",json.dumps(out,indent=2)+"\n")
    elif a.cmd=="benchmark":out=benchmark()
    else:
        out=status()
        if a.cmd=="export":
            d=a.drive.expanduser()
            if d.name!="XTREME Development Orchestrator" or not d.is_dir():raise ValueError("Dedicated Drive folder required")
            if not disk_floor_ok(ROOT,MIN_FREE_GIB+0.02):raise ValueError("Disk reserve")
            atomic(d/"MLX-RUNTIME.md","# ORACLE MLX Runtime\n\n"+json.dumps(out,indent=2)+"\n")
    print(json.dumps(out,indent=2))
if __name__=="__main__":main()
