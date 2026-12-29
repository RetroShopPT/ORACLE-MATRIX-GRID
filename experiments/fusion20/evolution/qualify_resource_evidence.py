"""Small Windows-only qualification using synthetic files and a child process.

No production lease is acquired; no actual resource is modified. For each
synthetic case, report visibility of the known child, not lock ownership.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from lease_resource_evidence import observe_windows, ResourceUser, windows_identity

CHILD = r"""
import msvcrt,sys,time,os,json,ctypes as c
from ctypes import wintypes as w
from pathlib import Path
p,ready,stop,mode=map(str,sys.argv[1:])
with open(p,'r+b',buffering=0) as f:
    if mode=='locked':
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    k=c.WinDLL("kernel32",use_last_error=True)
    k.GetCurrentProcess.restype=w.HANDLE
    k.GetProcessTimes.argtypes=[w.HANDLE]+[c.POINTER(w.FILETIME)]*4
    k.GetProcessTimes.restype=w.BOOL
    a,b,d,e=(w.FILETIME() for _ in range(4))
    if not k.GetProcessTimes(k.GetCurrentProcess(),*(c.byref(x) for x in (a,b,d,e))):
        raise RuntimeError("child_identity_failed")
    # Windows venv launcher PID may differ from actual Python process PID.
    identity={"pid":os.getpid(),"start_filetime":(a.dwHighDateTime<<32)|a.dwLowDateTime}
    temp=Path(ready+".tmp");temp.write_text(json.dumps(identity));temp.replace(ready)
    try:
        until=time.monotonic()+15
        while not Path(stop).exists() and time.monotonic()<until:
            time.sleep(.05)
    finally:
        if mode=='locked':
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
"""

def qualify(base):
    if os.name!="nt":
        raise RuntimeError("requires Windows")
    result=[]
    with tempfile.TemporaryDirectory(prefix="rm-synthetic-",dir=base) as tmp:
        td=Path(tmp)
        f=td/"fixture.lock";f.write_bytes(b"synthetic fixture")
        for mode in ("closed","open","locked"):
            ready=td/(mode+".ready");stop=td/(mode+".stop")
            proc=None; child=None
            try:
                if mode!="closed":
                    proc=subprocess.Popen([sys.executable,"-B","-c",CHILD,
                        str(f),str(ready),str(stop),mode],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    end=time.monotonic()+4
                    while not ready.exists() and proc.poll() is None and time.monotonic()<end:
                        time.sleep(.025)
                    if not ready.exists() or proc.poll() is not None:
                        raise RuntimeError("fixture_not_ready")
                    identity=json.loads(ready.read_text())
                    if set(identity)!={"pid","start_filetime"} or not all(type(v) is int and v>0 for v in identity.values()):
                        raise RuntimeError("fixture_identity_invalid")
                    child=ResourceUser(**identity)
                    if not windows_identity(child):raise RuntimeError("fixture_identity_unverified")
                r=observe_windows(f)
                # Compare known child while alive; never publish PID or creation time.
                live=proc is not None and proc.poll() is None and windows_identity(child)
                match=bool(live and any(
                    x["pid"]==child.pid and x["start_filetime"]==child.start_filetime and x["identity_verified"]
                    for x in r["resource_users"]))
                result.append({"mode":mode,"status":r["status"],"api_code":r["api_code"],
                    "known_live_child_visible":match,"launcher_pid_differs": bool(child is not None and proc.pid!=child.pid),"reported_users":r["reported_users"],
                    "owner_proven":r["owner_proven"],"lease_available":r["lease_available"],
                    "elapsed_ms":r["elapsed_ms"],"child_live_during_readback":live})
            finally:
                if proc is not None:
                    stop.write_text("stop")
                    proc.wait(timeout=17)
                    if proc.returncode!=0:raise RuntimeError("fixture_child_failed")
        unchanged=f.read_bytes()==b"synthetic fixture"
    return {"scope":"synthetic Windows resource visibility; never lock ownership",
            "results":result,"fixture_unchanged":unchanged,
            "qualified":unchanged and len(result)==3 and result[0]["status"]=="no_users_reported"
            and all(x["known_live_child_visible"] for x in result[1:])
            and all(x["owner_proven"] is False and x["lease_available"] is None for x in result)}

if __name__=="__main__":
    print(json.dumps(qualify(Path(sys.argv[1])),sort_keys=True),flush=True)
