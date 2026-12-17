#!/usr/bin/env python3
"""Explicit, serial execution of allowlisted internal Orchestrator jobs."""
import argparse, datetime as dt, fcntl, json, subprocess, sys
from pathlib import Path
from orchestrator import ROOT, atomic

def recipes(drive=None):
    python=sys.executable
    refresh=[python,str(ROOT/"orchestrator.py")]
    if drive: refresh.extend(["--drive",str(drive)])
    return {"self-test":[[python,"-m","unittest","-v"]],"refresh":[refresh,[python,str(ROOT/"plan.py")]]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task",choices=["self-test","refresh"])
    p.add_argument("--drive",type=Path)
    args=p.parse_args()
    state=ROOT/"state"; state.mkdir(exist_ok=True)
    with (state/"worker.lock").open("a") as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise SystemExit("Another Orchestrator worker is active")
        started=dt.datetime.now(dt.timezone.utc).isoformat()
        result={"task":args.task,"started_at":started,"steps":[],"status":"failed"}
        try:
            for command in recipes(args.drive)[args.task]:
                run=subprocess.run(command,cwd=ROOT,timeout=180,check=False)
                result["steps"].append({"exit_code":run.returncode})
                if run.returncode: return run.returncode
            result["status"]="passed"; return 0
        except subprocess.TimeoutExpired:
            result["status"]="timeout"; return 124
        finally:
            result["finished_at"]=dt.datetime.now(dt.timezone.utc).isoformat()
            atomic(state/"last-job.json",json.dumps(result,indent=2)+"\n")
if __name__=="__main__": raise SystemExit(main())

