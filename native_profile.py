"""Bounded native profiling, with exact equivalence before and after each trial."""
import argparse,fcntl,json,statistics,subprocess,tempfile
from pathlib import Path
from orchestrator import ROOT,atomic,MIN_FREE_GIB
from olie import guardian
from mlx_runtime import HOME,sufficient
from scheduler import bounded_run
REPORT=HOME/"native-profile-r18.json"
def run():
    if not sufficient(128*1024**2) or not guardian(True)["allowed"]:return {"status":"deferred"}
    with (ROOT/"state"/"worker.lock").open("a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return {"status":"worker_busy"}
        if not guardian(True)["allowed"]:return {"status":"deferred"}
        with tempfile.TemporaryDirectory(prefix="native-profile-",dir=HOME) as t:
            p=Path(t);f=ROOT/"technology_fixtures";base=["clang++","-O3","-std=c++17"]
            commands=[base+["-fno-vectorize","-fno-slp-vectorize","-DKERNEL=scalar","-c",str(f/"bench_kernel.cpp"),"-o","scalar.o"],base+["-DKERNEL=autovec","-c",str(f/"bench_kernel.cpp"),"-o","auto.o"],base+["-DKERNEL=neon","-DUSE_NEON","-c",str(f/"bench_kernel.cpp"),"-o","neon.o"],base+[str(f/"bench_main.cpp"),"scalar.o","auto.o","neon.o","-o","bench"],["./bench"]]
            for i,cmd in enumerate(commands):
                log=p/f"stage-{i}.log";r=bounded_run(cmd,p,log,60,disk_floor=MIN_FREE_GIB)
                if r["exit_code"]!=0:return {"status":"failed","stage":i,"exit_code":r["exit_code"],"diagnostic":log.read_text()[-1000:]}
            d=json.loads(log.read_text());d["median_ms"]={k:statistics.median(v) for k,v in d["timings_ms"].items()};d["neon_vs_scalar_ratio"]=d["median_ms"]["scalar_no_vector"]/d["median_ms"]["explicit_neon"];d["neon_vs_auto_ratio"]=d["median_ms"]["compiler_auto"]/d["median_ms"]["explicit_neon"];d["status"]="validated";d["compiler"]=subprocess.check_output(["clang++","--version"],text=True).splitlines()[0];d["scope"]="synthetic saturated byte arrays; scalar vectorization deliberately disabled; wall-clock profiling not Instruments or application performance"
            atomic(REPORT,json.dumps(d,indent=2)+"\n");return d
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("command",choices=["run","status"]);a=p.parse_args(argv);print(json.dumps(run() if a.command=="run" else json.loads(REPORT.read_text()) if REPORT.is_file() else {"status":"not_observed"},indent=2))
if __name__=="__main__":main()
