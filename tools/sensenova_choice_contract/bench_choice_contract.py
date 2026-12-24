"""Compare the pinned upstream smoke validator with the bounded local verifier.

Run with an independently retrieved upstream tests/smoke.py using --upstream.
No model or external service is invoked. Inputs are synthetic and evaluation-only.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import platform
import statistics
import time
from pathlib import Path
from choice_contract import validate_choice
from test_choice_contract import fixtures, QUESTION, OPTIONS

UPSTREAM_SHA256="6273999dbfc8c02d32f274f19711aba4186eb65a9f8cd506a784adb362d538a8"

def load_upstream(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=UPSTREAM_SHA256:
        raise ValueError("upstream smoke.py digest mismatch")
    spec=importlib.util.spec_from_file_location("pinned_upstream_smoke",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def run(path, rounds):
    smoke=load_upstream(path)
    cases=list(fixtures())
    def baseline(raw):
        try:
            result=json.loads(raw)
            answers=result["answers"]
            smoke.require(result["usage"]["input_tokens"]>0,"Empty input")
            smoke.require(answers.keys()=={QUESTION},"Mismatched question IDs")
            smoke.check_answer(answers[QUESTION],{"type":"choice","criteria":dict.fromkeys(OPTIONS)})
            return True
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError):
            return False
    def candidate(raw):
        return validate_choice(raw,QUESTION,OPTIONS).valid
    def scores(validate):
        mismatches=[name for name,raw,expected in cases if validate(raw)!=expected]
        return {"correct":len(cases)-len(mismatches),"total":len(cases),"mismatches":mismatches}
    def timed(validate):
        start=time.perf_counter_ns()
        for _,raw,_ in cases:validate(raw)
        return (time.perf_counter_ns()-start)/len(cases)/1000
    values={"baseline":[],"candidate":[]}
    for _ in range(10):
        timed(baseline);timed(candidate)
    for i in range(rounds):
        funcs=[("baseline",baseline),("candidate",candidate)]
        for label,fn in funcs[::1 if i%2==0 else -1]:
            values[label].append(timed(fn))
    def metrics(v):
        return {"p50_batch_amortized_us":round(statistics.median(v),3),
                "p95_batch_amortized_us":round(sorted(v)[math.ceil(.95*len(v))-1],3)}
    return {"synthetic_only":True,"python":platform.python_version(),"machine":platform.machine(),
            "upstream_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
            "fixture_sha256":hashlib.sha256(b"\n".join(raw for _,raw,_ in cases)).hexdigest(),
            "rounds":rounds,"cases":len(cases),"valid":sum(v for _,_,v in cases),
            "baseline":{**scores(baseline),**metrics(values["baseline"])},
            "candidate":{**scores(candidate),**metrics(values["candidate"])}}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--upstream",type=Path,required=True)
    p.add_argument("--rounds",type=int,default=200)
    args=p.parse_args()
    if not 1<=args.rounds<=1000:p.error("rounds must be between 1 and 1000")
    result=run(args.upstream,args.rounds)
    print(json.dumps(result,indent=2))
    if result["candidate"]["mismatches"]:raise SystemExit(1)
