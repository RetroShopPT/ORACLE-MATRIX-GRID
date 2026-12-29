"""Compare the pinned direct route with executable ARM lowering, not weights."""
import argparse
import hashlib
import json
import platform
from pathlib import Path
from collections import Counter
import random
from bench_extended_latency import evaluate, load
import arm64_extend_lowering as candidate
import extended_ccr as direct

BASELINE_COMMIT="d3afb7372981a673120bea4640a441322a27522c"
BASELINE_SHA256="5aeaa4b94314779bb5b2179ccff5591815599332beb3bdbdc3722b5d22ab2715"

def cases():
    rng=random.Random(2026122901)
    for n in (8,16,32):
        h=1<<(n-1);m=2*h-1
        edge=(0,1,h-1,h,h+1,m)
        pairs={(a,b) for a in edge for b in edge}
        while len(pairs)<1024:
            pairs.add((rng.getrandbits(n),rng.getrandbits(n)))
        for op in ("ADDX","SUBX"):
            for a,b in sorted(pairs):
                for x in (0,1):
                    for z in (0,1):yield op,n,a,b,x,z

def naive_unpadded(op,n,a,b,x,z):
    # Diagnostic counterexample, not an existing deployed implementation.
    i="ADCS" if op=="ADDX" else "SBCS"
    raw,(N,Z,C,V)=candidate.arm32_model(i,a,b,x if i=="ADCS" else 1-x)
    r=raw&((1<<n)-1); c=C if i=="ADCS" else 1-C
    return r,(c,N,int(z and r==0),V,c)

def correctness():
    details={}
    digest=hashlib.sha256()
    for args in cases():
        op,n,*_=args
        s=details.setdefault(f"{op}.{n}",Counter())
        expected=direct.extended_ccr(*args)
        naive=naive_unpadded(*args)
        actual=candidate.extended_ccr(*args)
        s["total"]+=1
        s["naive_wrong"]+=int(naive!=expected)
        s["lowering_wrong"]+=int(actual!=expected)
        for label,a,b in zip(("result","X","N","Z","V","C"),
                             (naive[0],*naive[1]),(expected[0],*expected[1])):
            s["naive_wrong_"+label]+=int(a!=b)
        digest.update((json.dumps([args,expected],separators=(",",":"))+"\n").encode())
    return {k:dict(v) for k,v in details.items()},digest.hexdigest()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--rounds",type=int,choices=(15,31,51),default=51)
    args=parser.parse_args()
    base=load(Path(__file__).with_name("extended_ccr.py"),"pinned_direct",BASELINE_SHA256)
    result=evaluate(base,candidate,args.rounds)
    result["baseline_commit"]=BASELINE_COMMIT
    result["baseline_sha256"]=BASELINE_SHA256
    result["scope"]="synthetic_route_and_arm_instruction_model_not_native_arm"
    result["correctness"],result["synthetic_vectors_and_answers_sha256"]=correctness()
    result["evaluation_only"]=True
    result["training"]=False
    result["native_arm_execution_confirmed"]=False
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=="__main__":main()
