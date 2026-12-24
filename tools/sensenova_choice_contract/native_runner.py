"""One-shot SenseNova native runner using the existing Oracle lease protocol.
Trusted root/profile are operator-side inputs, never user parameters.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ASSETS = {
    "exe": ("sensenova-decision-infer.exe", 76792320,
            "9b083df47a47349ded9ba866e12130058d7a77703524d6a797906af93ad0812d"),
    "model": ("SenseNova-Decision-4B-Q4_K_M.gguf", 2762724576,
              "d006bb664c707d8a1093708941523edfb1ae96e82b858dca798567042dbf55f4"),
    "projector": ("mmproj-SenseNova-Decision-4B-F16.gguf", 672423328,
                  "8f2f44450bbca8f9e5bbc14536eb5da2447fea761cd2e236be4d4d0512a96d34"),
}
MANIFEST = "nebu-qa-assets.json"
MAX_CONTEXT = 2048

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def verified_paths(profile, *, full=False):
    """Pin basename, real containment, size, mtime; full digest at staging.
    No untrusted model paths. The executable is hashed before every inference.
    """
    profile = Path(profile).resolve(strict=True)
    manifest_path = profile / MANIFEST
    if manifest_path.is_symlink() or not manifest_path.is_file() or manifest_path.stat().st_size > 8192:
        raise ValueError("asset_manifest")
    data = json.loads(manifest_path.read_bytes())
    if data.keys() != ASSETS.keys():
        raise ValueError("asset_keys")
    paths = {}
    for key, (basename, size, sha) in ASSETS.items():
        row = data[key]
        if (row.keys() != {"relative","bytes","sha256","mtime_ns"} or
                row["bytes"] != size or row["sha256"] != sha):
            raise ValueError("asset_identity")
        rel = Path(row["relative"])
        if rel.is_absolute() or ".." in rel.parts or rel.name != basename:
            raise ValueError("asset_path")
        path = profile / rel
        real = path.resolve(strict=True)
        if path.is_symlink() or real != path or not real.is_relative_to(profile) or not path.is_file():
            raise ValueError("asset_containment")
        stat = path.stat()
        if stat.st_size != size or stat.st_mtime_ns != row["mtime_ns"]:
            raise ValueError("asset_changed")
        if (full or key == "exe") and digest(path) != sha:
            raise ValueError("asset_hash")
        paths[key] = path
    return paths

def gpu_sample():
    proc = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.free,utilization.gpu,temperature.gpu",
                           "--format=csv,noheader,nounits"], capture_output=True, text=True,
                          timeout=5, check=True)
    used, free, util, temp = map(float, proc.stdout.strip().split(","))
    return used, free, util, temp

def make_native(root, profile):
    root, profile = Path(root).resolve(), Path(profile).resolve()
    # Existing production resource protocol, not a second coordinator.
    sys.path.insert(0, str(root/"xld"))
    sys.path.insert(0, str(root/"research-v4"))
    from oracle_priority import infer, Deferred, lock
    from fusion_v11 import idle as engines_idle
    import psutil
    def paused():
        return any((d/"PAUSE").exists() for d in (root,profile,root/"olie-specialist-c68k-arm64-v1",
                                                root/"olie53",root/"xld"))
    def native(raw):
        if type(raw) is not bytes or not 1<=len(raw)<=262144:
            return {"status":"integrity_failed","attempted":False}
        # Cheap nonblocking hint; infer() still authoritatively reacquires both locks.
        # Release immediately: do not reserve GPU while doing integrity I/O.
        try:
            with lock(root/"xld"/"oracle_priority.lock"), lock(root/"xld"/"worker.lock"):
                if (root/"xld"/"oracle_inference_active.json").exists() or paused():
                    return {"status":"deferred","attempted":False,"lease_completed":False,
                            "deferred_reason":"paused_or_recovery_required"}
        except OSError:
            return {"status":"deferred","attempted":False,"lease_completed":False,
                    "deferred_reason":"lease_unavailable"}
        try:
            assets = verified_paths(profile)
        except (OSError,ValueError,TypeError,KeyError):
            return {"status":"integrity_failed","attempted":False}
        pre = []
        samples = []
        own_child_done = False
        out = {"status":"deferred","attempted":False}
        def ready():
            try:
                g = gpu_sample()
                pre.append(g)
                return (not paused() and psutil.virtual_memory().available >= 10*1024**3 and
                        g[1] >= 6000 and g[2] <= 10 and g[3] < 68 and engines_idle())
            except Exception:
                return False
        def idle():
            try:
                return own_child_done and gpu_sample()[1]>=pre[-1][1]-256 and engines_idle()
            except Exception:
                return False
        def execute(budget):
            nonlocal own_child_done, out
            stop=threading.Event()
            def monitor():
                while not stop.is_set():
                    try:samples.append(gpu_sample())
                    except Exception:pass
                    stop.wait(.5)
            thread=threading.Thread(target=monitor,daemon=True)
            thread.start()
            began=time.perf_counter()
            env=os.environ.copy()
            env["PATH"]=os.pathsep.join((str(profile/"cuda-toolkit-12.9.1"/"bin"),
                                         str(assets["exe"].parent),env.get("PATH","")))
            env["SENSENOVA_DECISION_MAX_CTX"]=str(MAX_CONTEXT)
            env.pop("SENSENOVA_DECISION_VIDEO_ROOTS",None)
            try:
                try:
                    child=subprocess.Popen([str(assets[k]) for k in ("exe","model","projector")],
                                           stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                           env=env,cwd=profile,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
                except OSError:
                    own_child_done=True
                    return {"status":"runtime_failed","attempted":False}
                try:
                    stdout, stderr=child.communicate(raw,timeout=min(35,budget))
                    own_child_done=child.poll() is not None
                    out={"status":"completed" if child.returncode==0 and not stderr else "runtime_failed",
                         "attempted":True,"raw":stdout if child.returncode==0 and not stderr else b"",
                         "exitcode":child.returncode}
                except subprocess.TimeoutExpired:
                    child.kill() # only this experimental child; never a production process
                    child.communicate(timeout=10)
                    own_child_done=child.poll() is not None
                    out={"status":"timeout","attempted":True}
            finally:
                stop.set();thread.join(timeout=6)
            out["elapsed_ms"]=round((time.perf_counter()-began)*1000,3)
            return out
        try:
            with lock(profile/"build-job.lock"):
                # No waiting across a training cycle; deferral is normal.
                out=infer(root,execute,ready,idle,wait=1,budget=60)
                out["lease_completed"]=True
        except Deferred as exc:
            reason=str(exc)
            if reason not in ("oracle_priority_busy_or_unavailable","oracle_recovery_required",
                              "olie_safe_point_timeout","gpu_or_memory_not_ready"):
                reason="admission_deferred"
            out=dict(out,status="deferred",lease_completed=False,raw=b"",deferred_reason=reason)
        except OSError:
            out=dict(out,status="deferred",lease_completed=False,raw=b"")
        # No raw stderr or prompt is recorded.
        out["gpu_peak_sampled_mib"]=max((g[0] for g in samples),default=None)
        out["gpu_samples"]=len(samples)
        return out
    return native
