"""Reproduce the independent C differential check; public synthetic fixtures only."""
import argparse
import random
import subprocess
import tempfile
from pathlib import Path
from audit_v42_c_suffix import native_key

def check(cc):
    rng = random.Random(137)
    cases, pairs = [], []
    for n in range(1,13):
        for _ in range(200):
            x = rng.getrandbits(32)
            y = x ^ (rng.getrandbits(32) & ~(255 | (255 << n)))
            cases.extend(((x,n),(y,n)))
            pairs.append((x,y,n))
    def prompt(x,n):
        return f"C: uint32_t x={x}u; x ^= x >> {n}; return x & 255u;"
    with tempfile.TemporaryDirectory() as temp:
        exe=Path(temp)/"ref.exe"
        subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                        str(Path(__file__).with_name("reference_native.c")), "-o", str(exe)],check=True,timeout=20)
        result=subprocess.check_output([str(exe)],input="".join(f"{x} {n}\n" for x,n in cases).encode(),timeout=8).decode().splitlines()
    if len(result)!=2*len(pairs):
        raise ValueError("unexpected reference coverage")
    for i,(x,y,n) in enumerate(pairs):
        if result[2*i]!=result[2*i+1] or native_key(prompt(x,n))!=native_key(prompt(y,n)):
            raise ValueError("native projection discrepancy")
    print(f"{len(result)} C evaluations; {len(pairs)} pairs; 0 discrepancies")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc",default="cc")
    check(p.parse_args().cc)
