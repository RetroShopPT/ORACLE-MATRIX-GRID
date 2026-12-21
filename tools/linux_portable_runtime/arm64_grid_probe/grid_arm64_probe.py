#!/usr/bin/env python3
"""Isolated ARM64 result-only verification and CPU scaling probe."""
import hashlib, json, random, re, statistics, subprocess, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
OPS=("add w0,w0,w1","sub w0,w0,w1","and w0,w0,w1","orr w0,w0,w1","eor w0,w0,w1","ror w0,w0,#16","bfi w0,w1,#0,#8","bfi w0,w1,#0,#16","sxth w0,w0","mvn w0,w0")
MASK=0xffffffff
PAT=re.compile(r"W0=(0|[1-9][0-9]{0,9}), W1=(0|[1-9][0-9]{0,9})\. (.+); Unsigned W0\?")
def decode(q):
    if not isinstance(q,str) or len(q)>256: raise ValueError("invalid input")
    m=PAT.fullmatch(q)
    if not m: raise ValueError("format")
    x,y=map(int,m.group(1,2))
    names=m[3].split("; ")
    if x>MASK or y>MASK or not 2<=len(names)<=4 or any(n not in OPS for n in names): raise ValueError("scope")
    return x,y,tuple(OPS.index(n) for n in names)
def solve(q):
    x,y,ops=decode(q)
    for op in ops:
        if op==0:x=x+y
        elif op==1:x=x-y
        elif op==2:x=x&y
        elif op==3:x=x|y
        elif op==4:x=x^y
        elif op==5:x=(x>>16)|(x<<16)
        elif op==6:x=(x&0xffffff00)|(y&255)
        elif op==7:x=(x&0xffff0000)|(y&65535)
        elif op==8:x=(x&65535)-(65536 if x&32768 else 0)
        elif op==9:x=~x
        x &= MASK
    return x
def prompts():
    rng=random.Random(9212647)
    edges=(0,1,127,128,255,256,32767,32768,65535,65536,0x7fffffff,0x80000000,MASK)
    rows=[]
    for i in range(60000):
        x,y=(edges[i%len(edges)],edges[(i//len(edges))%len(edges)]) if i<676 else (rng.getrandbits(32),rng.getrandbits(32))
        ops=rng.choices(OPS,k=2+i%3)
        rows.append(f"W0={x}, W1={y}. "+"; ".join(ops)+"; Unsigned W0?")
    return rows
def chunk(rows):
    return [solve(q) for q in rows]
C=r'''
#include <stdint.h>
#include <stdio.h>
#include <inttypes.h>
int main(void){
uint32_t x,y; unsigned n,o;
while(scanf("%"SCNu32" %"SCNu32" %u",&x,&y,&n)==3){
for(unsigned j=0;j<n;j++){
if(scanf("%u",&o)!=1)return 2;
switch(o){
case 0:x+=y;break; case 1:x-=y;break; case 2:x&=y;break;
case 3:x|=y;break; case 4:x^=y;break;
case 5:x=(x>>16)|(x<<16);break;
case 6:x=(x&UINT32_C(0xffffff00))|(y&255u);break;
case 7:x=(x&UINT32_C(0xffff0000))|(y&65535u);break;
case 8:x=(x&32768u)?(x|UINT32_C(0xffff0000)):(x&65535u);break;
case 9:x=UINT32_MAX-x;break; default:return 3;}}
printf("%"PRIu32"\n",x);}
return 0;}
'''
def run_fixed(compiler, work):
    """Fixed corpus, fixed C reference; no network inputs or training."""
    import os, struct
    compiler=Path(compiler)
    if os.name!="posix" or compiler not in (Path("/usr/bin/clang"),Path("/usr/bin/gcc")):
        raise ValueError("unapproved ARM64 reference compiler")
    rows=prompts()
    if len(rows)!=60000 or hashlib.sha256(json.dumps(rows).encode()).hexdigest()!="3bad70d7ed7ddc2afcf887f7ea02977101174764fe7ab5c2c5e6a154ac5237b5":
        raise ValueError("frozen probe mismatch")
    with tempfile.TemporaryDirectory(prefix="grid-arm64-",dir=work) as d:
        p=Path(d); (p/"reference.c").write_text(C)
        subprocess.run([str(compiler),"-O2","-std=c11","-Wall","-Wextra","-Werror",str(p/"reference.c"),"-o",str(p/"reference")],check=True,capture_output=True,timeout=15)
        data="".join(f"{x} {y} {len(ops)} "+" ".join(map(str,ops))+"\n" for x,y,ops in map(decode,rows))
        ref=list(map(int,subprocess.run([str(p/"reference")],input=data,text=True,capture_output=True,check=True,timeout=10).stdout.split()))
        if len(ref)!=len(rows): raise ValueError("reference row count")
    half=(len(rows)+1)//2
    with ProcessPoolExecutor(max_workers=2) as pool:
        out=[x for block in pool.map(chunk,(rows[:half],rows[half:])) for x in block]
    if out!=ref: raise ValueError("reference disagreement")
    return hashlib.sha256(b"arm64-block47-v1\0"+bytes.fromhex("3bad70d7ed7ddc2afcf887f7ea02977101174764fe7ab5c2c5e6a154ac5237b5")+b"".join(struct.pack("<I",x) for x in out)).hexdigest()

if __name__=="__main__":
    print(run_fixed(Path("/usr/bin/clang"),Path(".")))
