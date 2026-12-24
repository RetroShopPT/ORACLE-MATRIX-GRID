"""Cross-check projection equivalence with independent C, no holdout inputs."""
import pathlib
import os
import subprocess
import tempfile
import sys
import unittest
from prepare_v42 import projection

HERE=pathlib.Path(__file__).resolve().parent
if not (HERE/"projection42.py").is_file():sys.path.insert(0,str(HERE.parent/"v42-independent"))
from projection42 import key as baseline_key

def cases():
    # 29 legal shifts and every nibble. Vary only discarded input bits, then
    # create a negative control by changing a relevant bit.
    for n in range(29):
        mask=15<<n
        for v in range(16):
            keep=(0xa5a5a5a5 & ~mask)
            x=keep|(v<<n)
            yield (0,n,x,0),(0,n,x^((~mask)&0xffffffff),0),(0,n,x^(1<<n),0)
            yield (1,n,x,v),(1,n,x^mask,v^0xfffffff0),(1,n,x,v^1)

def prompt(c):
    op,n,x,b=c
    if op==0:return f"Extract bits {n+3}..{n} inclusive of {x} (LSB=0)."
    return f"Replace bits {n+3}..{n} of {x} with low nibble of {b} (LSB=0)."

def check(cc=None):
    cc=cc or os.environ.get("CC","cc")
    groups=list(cases())
    # Historical v42 projection lacked extraction and used overwritten x bits.
    old_recognized=0;old_matched=0;got=0;negative=0
    values=[]
    with tempfile.TemporaryDirectory() as d:
        exe=pathlib.Path(d)/("ref.exe" if os.name=="nt" else "ref")
        subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror",str(HERE/"projection_reference.c"),"-o",str(exe)],check=True,timeout=20)
        values=subprocess.check_output([str(exe)],input="".join("%d %d %d %d\n"%c for group in groups for c in group).encode(),timeout=10).decode().splitlines()
    if len(values)!=3*len(groups):raise AssertionError("C output count")
    for i,(a,b,c) in enumerate(groups):
        k=[projection(prompt(x),lambda q:None,lambda r:None) for x in (a,b,c)]
        x,y,z=values[3*i:3*i+3]
        ka,kb=baseline_key(prompt(a)),baseline_key(prompt(b))
        if ka is not None:
            old_recognized+=1
            if ka==kb:old_matched+=1
        if k[0] is not None and k[0]==k[1] and x==y:got+=1
        if k[0] is not None and k[0]!=k[2] and x!=z:negative+=1
    return dict(groups=len(groups),c_outputs=len(values),baseline_recognized=old_recognized,
                baseline_equivalent_pairs=old_matched,candidate_equivalent_pairs=got,
                candidate_negative_controls=negative)

class CProjectionTest(unittest.TestCase):
    def test_reference(self):
        r=check()
        self.assertEqual(r["groups"],928)
        self.assertEqual(r["candidate_equivalent_pairs"],r["groups"])
        self.assertEqual(r["candidate_negative_controls"],r["groups"])
        self.assertEqual(r["baseline_equivalent_pairs"],0)

if __name__=="__main__":
    import json
    print(json.dumps(check()))
