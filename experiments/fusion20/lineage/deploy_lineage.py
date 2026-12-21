"""Explicit, reversible metadata-only deployment; does not launch a worker."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from patch_worker import patch_worker

def atomic(path, data):
    tmp = path.with_name(path.name + ".lineage.tmp")
    with tmp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()

def deploy(root, wait):
    lab = Path(__file__).parent
    worker = root / "olie-technical-v21" / "specialist_worker_v1.py"
    target = worker.with_name("adapter_lineage.py")
    sys.path[:0] = [str(worker.parent), str(root / "xld")]
    from guard import lock, gate
    from oracle_priority import training_blocked
    from interactive_guard import interactive_busy
    pauses = [worker.parent / "PAUSE", root / "olie-specialist-c68k-arm64-v1" / "PAUSE"]
    deadline = time.monotonic() + wait
    attempts = 0
    while time.monotonic() < deadline:
        attempts += 1
        if any(f.exists() for f in pauses):
            return {"status":"deferred","reason":"pause","attempts":attempts}
        if training_blocked(root) or interactive_busy(root):
            return {"status":"deferred","reason":"interactive","attempts":attempts}
        try:
            with lock(root / "xld" / "worker.lock"):
                if any(f.exists() for f in pauses) or training_blocked(root) or interactive_busy(root):
                    return {"status":"deferred","reason":"resource policy","attempts":attempts}
                try:
                    gate(root,time.monotonic(),True)
                except (OSError,ValueError,RuntimeError):
                    return {"status":"deferred","reason":"resource gate","attempts":attempts}
                if target.exists():
                    return {"status":"deferred","reason":"existing module; review","attempts":attempts}
                raw = worker.read_bytes()
                candidate = patch_worker(worker.read_text(encoding="utf-8-sig"))
                if candidate != (lab / "specialist_worker_candidate.py").read_text(encoding="utf-8"):
                    return {"status":"deferred","reason":"source changed after audit","attempts":attempts}
                module = (lab / "adapter_lineage.py").read_bytes()
                compile(module, str(target), "exec")
                stamp = time.strftime("%Y%m%d-%H%M%S")
                backup = worker.with_name(worker.name + ".before-lineage-" + stamp + ".bak")
                with backup.open("xb") as f:
                    f.write(raw)
                    f.flush()
                    os.fsync(f.fileno())
                if backup.read_bytes() != raw:
                    raise RuntimeError("backup verification failed")
                try:
                    atomic(target,module)
                    atomic(worker,candidate.encode("utf-8"))
                    assert worker.read_text(encoding="utf-8")==candidate
                    assert target.read_bytes()==module
                    compile(worker.read_bytes(),str(worker),"exec")
                except Exception:
                    atomic(worker,raw)
                    if target.is_file() and target.read_bytes()==module:
                        target.unlink()
                    raise
                return {"status":"installed","attempts":attempts,"backup":backup.name,
                        "before":hashlib.sha256(raw).hexdigest(),
                        "after":hashlib.sha256(worker.read_bytes()).hexdigest()}
        except OSError:
            time.sleep(.8)
    return {"status":"deferred","reason":"lock unavailable","attempts":attempts}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--wait",type=float,default=45)
    args=p.parse_args()
    print(json.dumps(deploy(args.root.resolve(),min(90,max(1,args.wait)))))
