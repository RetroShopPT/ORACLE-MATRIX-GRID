"""Synthetic differential suite. None of these test cases is a training row."""
import json
import os
import pathlib
import subprocess
import tempfile
from carry16 import encode, operand_key, lookup, prompt, steps

HERE=pathlib.Path(__file__).parent.resolve()

def reference(cases, cc=None):
    cc=cc or os.environ.get("CC","cc")
    with tempfile.TemporaryDirectory() as d:
        exe=pathlib.Path(d)/("ref.exe" if os.name=="nt" else "ref")
        subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror",str(HERE/"reference.c"),"-o",str(exe)],
                       check=True,timeout=30)
        raw=subprocess.check_output([str(exe)],input="".join("%d %d %d\n"%tuple(c) for c in cases).encode(),timeout=20)
    v=raw.decode("ascii").splitlines()
    if len(v)!=len(cases):
        raise ValueError("C reference count")
    return v

def synthetic():
    # 1024 values across the 16-bit range; sample at the exact carry boundary
    # and on both sides, plus extremes; preserve independent negative controls.
    base=set()
    for x in range(0,65536,64):
        for cin in (0,1):
            cut=65536-x-cin
            for y in (0,65535,cut-1,cut,cut+1):
                if 0<=y<=65535:
                    a,b=sorted((x,y))
                    base.add((a,b,cin))
    return sorted(base)

def check(cc=None):
    base=synthetic()
    variant=[(x|0xa5a50000,y|0x5a5a0000,c) for x,y,c in base]
    swapped=[(y,x,c) for x,y,c in base]
    tests=base+variant+swapped
    refs=reference(tests,cc)
    correct=sum(encode(*c)==want for c,want in zip(tests,refs))
    direct=sum(lookup(prompt(*c))["answer"]==want.rsplit(",",1)[1] for c,want in zip(tests,refs))
    controls=sum(operand_key(*a)==operand_key(*b)==operand_key(*c) and
                 steps(*a)[-1]==steps(*b)[-1]==steps(*c)[-1]
                 for a,b,c in zip(base,variant,swapped))
    return dict(unique_projected=len(base),total=len(tests),full_trace_correct=correct,
                direct_correct=direct,projection_controls=controls,
                zero=sum(w.endswith(",0") for w in refs),one=sum(w.endswith(",1") for w in refs))

if __name__=="__main__":
    r=check()
    print(json.dumps(r,sort_keys=True))
    assert r["full_trace_correct"]==r["direct_correct"]==r["total"]
    assert r["projection_controls"]==r["unique_projected"]
