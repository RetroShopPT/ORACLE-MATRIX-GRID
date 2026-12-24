"""Comparable synthetic paired reports; no live data/model workload."""
import itertools
import json
import statistics
import time
from test_family_evidence import rows_for, phase, baseline
from family_evidence import paired_families, aggregate_bounds

def percentile(values, p):
    s=sorted(values)
    return s[(len(s)*p+99)//100-1]

def main():
    rows=rows_for(10,3)
    before=phase([False]*3+[True]*4+[False]*3)
    after_a=phase([False]*3+[True]*6+[False])
    after_b=phase([True]*2+[False]+[True]*4+[False]*3)
    cases=[(before,after_a,0),(before,after_b,2)]
    # All placements of two corrections given four initial correct cases.
    cases=[]
    for positions in itertools.combinations(range(10),4):
        for fixes in itertools.combinations([i for i in range(10) if i not in positions],2):
            b=phase(i in positions for i in range(10))
            a=phase(i in positions or i in fixes for i in range(10))
            cases.append((b,a,sum(i<3 for i in fixes)))
    # Baseline is only the old aggregate; cannot identify family gains.
    # Candidate must match existing counts and direct correction positions.
    reports=[];matches=0;qualified=0
    for b,a,truth in cases:
        basic=baseline(b,a)
        p=paired_families(rows,b,a)
        matches+=({k:p["totals"][k] for k in basic}==basic)
        qualified+=p["families"]["execute"]["corrections"]==truth
        reports.append(basic)
    assert len({tuple(x.items()) for x in reports})==1
    assert matches==qualified==len(cases)
    lat={"aggregate":[],"paired":[]}
    for i,(b,a,_) in enumerate(cases):
        funcs=[("aggregate",lambda:baseline(b,a)),
               ("paired",lambda:paired_families(rows,b,a))]
        if i%2:funcs.reverse()
        for name,f in funcs:
            t=time.perf_counter_ns();f();lat[name].append(time.perf_counter_ns()-t)
    counts=aggregate_bounds({"execute":3,"translate":7},reports[0])
    print(json.dumps({"synthetic_cases":len(cases),"aggregate_distinct_reports":1,
                      "aggregate_unambiguous_execution_gain":0,"paired_exact_family_counts":qualified,
                      "unchanged_aggregate_counts":matches,"execution_gain_bounds":counts["families"]["execute"],
                      "latency_us":{k:{"p50":round(statistics.median(v)/1000,3),
                                      "p95":round(percentile(v,95)/1000,3)} for k,v in lat.items()},
                      "independence_verified":False,"production_changed":False}))
if __name__=="__main__":main()
