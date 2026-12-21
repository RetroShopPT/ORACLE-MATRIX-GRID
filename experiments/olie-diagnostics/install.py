"""Reversible worker instrumentation; uses the existing shared worker lock."""
from pathlib import Path
import hashlib
import os
import shutil
import sys
import tempfile
from patch_worker import candidate

HERE=Path(__file__).resolve().parent
DIR=HERE.parent
ROOT=DIR.parent
sys.path.insert(0,str(DIR))
from guard import lock

def sha(data):
    return hashlib.sha256(data).hexdigest()

def replace(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data); name=f.name
    try:
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)

def main():
    worker=DIR/"specialist_worker_v1.py"
    mod=DIR/"output_diagnostics.py"
    backup=DIR/"specialist_worker_v1.py.pre-output-diagnostics"
    for p in (DIR,ROOT/"olie-specialist-c68k-arm64-v1",ROOT):
        if (p/"PAUSE").exists():raise RuntimeError("pause active")
    with lock(ROOT/"xld/worker.lock"):
        old=worker.read_bytes()
        new=(HERE/"candidate.py").read_bytes()
        code=(HERE/"output_diagnostics.py").read_bytes()
        if sha(old)!=(HERE/"tested-before.sha256").read_text("ascii").strip():
            raise ValueError("worker drift")
        if sha(new)!=(HERE/"tested-after.sha256").read_text("ascii").strip():
            raise ValueError("candidate drift")
        if new.decode("utf8").replace("\r\n","\n")!=candidate(old.decode("utf-8-sig").replace("\r\n","\n")):
            raise ValueError("candidate mismatch")
        if backup.exists() or mod.exists():raise FileExistsError("existing installation")
        compile(code,str(mod),"exec")
        with backup.open("xb") as f:f.write(old)
        try:
            replace(mod,code)
            replace(worker,new)
            if worker.read_bytes()!=new or mod.read_bytes()!=code:raise ValueError("verification")
            compile(worker.read_bytes(),str(worker),"exec")
        except Exception:
            replace(worker,old)
            if mod.exists() and mod.read_bytes()==code:mod.unlink()
            raise
        print("installed",sha(old),sha(new))

if __name__=="__main__":
    main()
