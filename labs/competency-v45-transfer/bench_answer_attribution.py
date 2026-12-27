"""Public synthetic QA only; no model, training, or frozen holdout."""
from itertools import product
from time import perf_counter_ns
from statistics import median
import json
from bench_terminal_control_pairs import B, C, E, CFG
from terminal_control_pairs import run_terminal_control_pairs
from paired_run import percentile

def run_fixture(cases, attribution, *, parent=None):
    rows = [dict(id=str(k), family=f, prompt=str(k), answer=a)
            for k,(f,a,b,c) in enumerate(cases)]
    payloads = {str(k):(b,c) for k,(f,a,b,c) in enumerate(cases)}
    def generate(arm,requests):
        return [(t,payloads[p][arm=="candidate"]) for t,p in reversed(requests)], dict(total_ms=7,first_step_ms=2)
    if parent is not None:
        return parent(rows,generate,lambda:None,paired=True,**CFG)
    return run_terminal_control_pairs(rows,generate,lambda:None,paired=True,answer_attribution=attribution,**CFG)

def ambiguous(carry="1"):
    # Identical visible old metrics; strict gains arise from different pairs.
    other = "0" if carry=="1" else "1"
    n,m=int(carry),int(other)
    a=[("execute",carry,(n,8,9),(n,8)),("execute",carry,(n,8,9),(m,8))]
    b=[("execute",carry,(m,8,9),(n,8)),("execute",carry,(m,8,9),(m,8))]
    return a,b

def oracle(i,j):
    # Independent case table E, strict correctness from the original fixtures.
    baseline = i == 4
    candidate = j in (0,4)
    if E[i][j]==0:
        return "exact_prefix_correct" if candidate else "exact_prefix_incorrect"
    return ("other_both_correct" if baseline and candidate else
            "other_regression" if baseline else "other_gain" if candidate else "other_neither_correct")

def run(rounds=160):
    for answer in ("0","1"):
        a,b=ambiguous(answer)
        assert run_fixture(a,False)==run_fixture(b,False)
        x,y=run_fixture(a,True),run_fixture(b,True)
        assert x["answer_attribution"]["execute"]["exact_prefix_correct"]==1
        assert y["answer_attribution"]["execute"]["exact_prefix_correct"]==0
    cases=[(f,"1",B[i],C[j]) for f in ("execute","translate") for i,j in product(range(len(B)),range(len(C)))]
    for f,a,b,c in cases:
        r=run_fixture([(f,a,b,c)],True)
        key=oracle(B.index(b),C.index(c))
        assert r["answer_attribution"][f][key]==1
    old,new=run_fixture(cases,False),run_fixture(cases,True)
    assert old=={k:v for k,v in new.items() if k!="answer_attribution"}
    times={False:[],True:[]}
    for i in range(rounds):
        for flag in ((False,True) if i%2==0 else (True,False)):
            start=perf_counter_ns()
            r=run_fixture(cases,flag)
            times[flag].append((perf_counter_ns()-start)/1e6)
            assert r==(new if flag else old)
    return dict(pairs=len(cases),rounds=rounds,ambiguous_histories=2,
          old_fields_identical=True,attribution=new["answer_attribution"],
          ms_per_same_synthetic_batch={str(flag):dict(p50=round(median(v),6),p95=round(percentile(v,.95),6)) for flag,v in times.items()},
          model_evaluated=False,training=False,holdout=False)

def compare_parent(path, rounds=160):
    """Run only the pinned trusted parent source from the experimental PR."""
    import hashlib
    import importlib.util
    from pathlib import Path
    digest=hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if digest!="412636ada12c000f2951618f08eb80b14d3c1ca65edadac550d8cff1e559db56":
        raise ValueError("unexpected parent source")
    spec=importlib.util.spec_from_file_location("verified_parent_terminal",path)
    parent=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parent)
    old=parent.run_terminal_control_pairs
    cases=[(f,"1",B[i],C[j]) for f in ("execute","translate") for i,j in product(range(len(B)),range(len(C)))]
    def legacy(r):return {k:v for k,v in r.items() if k!="answer_attribution"}
    for rows in [[case] for case in cases]+[cases]+[x for a in ("0","1") for x in ambiguous(a)]:
        assert run_fixture(rows,False,parent=old)==legacy(run_fixture(rows,True))
    reference=run_fixture(cases,False,parent=old)
    times=[[],[]]
    for i in range(rounds):
        for arm in ((0,1) if i%2==0 else (1,0)):
            t=perf_counter_ns()
            r=run_fixture(cases,False,parent=old) if arm==0 else run_fixture(cases,True)
            times[arm].append((perf_counter_ns()-t)/1e6)
            assert legacy(r)==reference
    return dict(parent_source_sha256=digest,same_legacy_fields=True,rounds_per_arm=rounds,
       same_84_pairs_ms={a:dict(p50=round(median(v),6),p95=round(percentile(v,.95),6)) for a,v in zip(("parent","candidate"),times)})

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--parent",help="local source from pinned parent commit")
    args=parser.parse_args()
    result=run()
    if args.parent:result["actual_parent_comparison"]=compare_parent(args.parent)
    print(json.dumps(result,sort_keys=True,indent=2))
