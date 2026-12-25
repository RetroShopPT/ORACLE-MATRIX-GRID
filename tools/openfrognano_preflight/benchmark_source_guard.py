"""Synthetic source verification benchmark, identical backend interface.

The old implementation is supplied by the caller as a separately preserved
module file. No model, source weights, shared queues or production files.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import statistics
import sys
import tempfile
import time
from unittest.mock import patch

def module(path,name):
    path=Path(path).absolute()
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def pin(data):
    return len(data),"sha256",hashlib.sha256(data).hexdigest()

def percentile(samples,p):
    return sorted(samples)[max(0,int(__import__("math").ceil(p*len(samples)))-1)]

def run(mod,base,mode,repeats):
    elapsed=[]
    passed=0
    accepted_corrupt=0
    errors={}
    # 12 files, ~1.5 MiB. Deliberate same-size altered first input.
    payload={f"f{i:02}.bin":bytes([i])*131072 for i in range(12)}
    pins={name:pin(data) for name,data in payload.items()}
    for _ in range(repeats):
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            root=Path(tmp)
            for name,data in payload.items(): (root/name).write_bytes(data)
            target=root/"f00.bin"
            initial=target.stat()
            changed=b"x"+payload[target.name][1:]
            real=mod.verify_file
            def wrapped(*args):
                value=real(*args)
                if mode=="mutation" and args[1]==target.name:
                    target.write_bytes(changed)
                    # Windows st_ctime reflects creation; keep mtime equal.
                    os.utime(target,ns=(initial.st_atime_ns,initial.st_mtime_ns))
                return value
            t=time.perf_counter_ns()
            try:
                with patch.object(mod,"verify_file",side_effect=wrapped):
                    mod.verify_set(root,pins,lambda:True)
                accepted=True
            except (OSError,ValueError) as exc:
                accepted=False
                k=type(exc).__name__+":"+str(getattr(exc,"winerror",None) or exc)
                # Omit path/locale-bearing text on native errors.
                if isinstance(exc,OSError): k=type(exc).__name__+":"+str(getattr(exc,"winerror",None))
                errors[k]=errors.get(k,0)+1
            elapsed.append((time.perf_counter_ns()-t)/1e6)
            correct=accepted==(mode=="valid")
            passed+=correct
            accepted_corrupt+=accepted and target.read_bytes()!=payload[target.name]
    return dict(cases=repeats,correct=passed,accepted_corrupt=accepted_corrupt,
                p50_ms=statistics.median(elapsed),p95_ms=percentile(elapsed,.95),
                errors=errors)

def main():
    old=module(sys.argv[1],"guard_baseline")
    new=module(sys.argv[2],"guard_candidate")
    base=Path(sys.argv[3])
    output=Path(sys.argv[4])
    # Interleave two equal rounds to reduce filesystem-order bias.
    result={"platform":sys.platform,"python":sys.version.split()[0],"files":12,
            "bytes_per_case":12*131072,"trial_order":["baseline","candidate","candidate","baseline"],
            "rounds":[]}
    for label,mod in (("baseline",old),("candidate",new),("candidate",new),("baseline",old)):
        result["rounds"].append(dict(variant=label,valid=run(mod,base,"valid",12),
                                    mutation=run(mod,base,"mutation",16)))
    with output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.flush();os.fsync(f.fileno())
    print(json.dumps(result,sort_keys=True))

if __name__=="__main__":main()
