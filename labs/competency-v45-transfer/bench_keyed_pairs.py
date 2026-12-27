"""Original synthetic transport controls, never used for training or V45 holdout."""
import json
import math
import platform
import random
import statistics
import time

from diagnostic_pairs import run_token_pairs

ROWS = tuple(dict(id=f"synthetic-{i}", prompt=str(i+100),
                  family="translate" if i%2 else "execute",
                  answer=str(i+100)) for i in range(96))
BATCH = 8
CONFIG = dict(eos_ids=(9,), pad_id=0, budget=4, special_ids=(0,9),
              decode=lambda x: str(x[0]) if x else "", batch_size=BATCH,
              diagnostics=True)
TIMING = dict(total_ms=7, first_step_ms=2)

def replies(arm, requests, mode, seed):
    # The opaque ticket travels WITH the response, not assigned at collection.
    out = [(ticket, (int(prompt),9)) for ticket,prompt in requests]
    if mode == "reverse_candidate" and arm=="candidate":
        out.reverse()
    elif mode == "shuffle":
        random.Random(seed).shuffle(out)
    elif mode == "duplicate_candidate" and arm=="candidate":
        out[-1]=out[0]
    elif mode == "foreign_candidate" and arm=="candidate":
        out[-1]=("unexpected",out[-1][1])
    return out, TIMING

def legacy(mode, seed):
    counter=0
    def generate(arm,prompts):
        nonlocal counter
        requests=tuple((f"legacy-{counter}-{i}",p) for i,p in enumerate(prompts))
        counter+=1
        responses,timing=replies(arm,requests,mode,seed)
        return [seq for _,seq in responses],timing
    return run_token_pairs(ROWS,generate,lambda:None,**CONFIG)

def correct(result):
    return all(v["baseline"]==v["candidate"]==v["total"]
               and v["gains"]==v["regressions"]==0 for v in result["scores"].values())

def evaluate(fn):
    results={}
    for mode in ("ordered","reverse_candidate","shuffle","duplicate_candidate","foreign_candidate"):
        accepted=exact=0
        baseline_correct=candidate_correct=0
        for seed in range(32):
            try:
                r=fn(mode,seed)
            except ValueError:
                continue
            accepted+=1
            exact+=correct(r)
            baseline_correct+=sum(v["baseline"] for v in r["scores"].values())
            candidate_correct+=sum(v["candidate"] for v in r["scores"].values())
        results[mode]=dict(scenarios=32,accepted=accepted,rejected=32-accepted,
                           exact=exact,baseline_correct=baseline_correct,
                           candidate_correct=candidate_correct)
    return results

def measure(functions):
    samples={name:[] for name in functions}
    for _ in range(5):
        for fn in functions.values():fn("ordered",0)
    for i in range(80):
        pairs=list(functions.items())
        if i%2:pairs.reverse()
        for name,fn in pairs:
            t=time.perf_counter_ns()
            r=fn("ordered",i)
            samples[name].append((time.perf_counter_ns()-t)/1e6)
            assert correct(r)
    return {name:dict(rounds=len(vals),p50_ms=round(statistics.median(vals),3),
                      p95_ms=round(sorted(vals)[math.ceil(len(vals)*.95)-1],3))
            for name,vals in samples.items()}

if __name__=="__main__":
    functions={"baseline":legacy}
    try:
        from keyed_pairs import run_keyed_token_pairs
    except ModuleNotFoundError as e:
        if e.name!="keyed_pairs":raise
    else:
        def keyed(mode,seed):
            return run_keyed_token_pairs(ROWS,lambda arm,req: replies(arm,req,mode,seed),
                                         lambda:None,**CONFIG)
        functions["candidate"]=keyed
    print(json.dumps(dict(environment=dict(system=platform.system(),arch=platform.machine(),
                        python=platform.python_version(),grid_node=False),
                        rows=len(ROWS),batch=BATCH,synthetic_only=True,
                        accuracy={name:evaluate(fn) for name,fn in functions.items()},
                        wall_time=measure(functions)),indent=2,sort_keys=True))
