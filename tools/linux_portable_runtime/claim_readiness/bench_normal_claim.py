"""Paired CPU-only protocol normal path; no transport or production latency."""
import argparse
import json
from pathlib import Path
import statistics
import time

from test_claim_readiness import CASES, load, one


def run(m, repeats):
    t=time.perf_counter()
    for _ in range(repeats):
        for name,allowed in CASES:
            if allowed and not one(m,name):
                raise AssertionError("fresh case rejected")
    return time.perf_counter()-t


def main():
    p=argparse.ArgumentParser()
    p.add_argument("baseline",type=Path)
    p.add_argument("candidate",type=Path)
    p.add_argument("--repeats",type=int,default=300)
    a=p.parse_args()
    if not 1<=a.repeats<=500:p.error("bounded repeats: 1..500")
    modules={"baseline":load(a.baseline),"candidate":load(a.candidate)}
    values={k:[] for k in modules}
    # Alternate order to reduce time drift bias.
    for i in range(6):
        order=tuple(modules) if i%2==0 else tuple(reversed(modules))
        for k in order:values[k].append(run(modules[k],a.repeats))
    medians={k:statistics.median(v) for k,v in values.items()}
    print(json.dumps({"normal_flows_per_run":a.repeats*sum(ok for _,ok in CASES),
                      "runs":6,"seconds":values,"medians":medians,
                      "candidate_over_baseline":medians["candidate"]/medians["baseline"]},sort_keys=True))


if __name__=="__main__":
    main()
