"""Synthetic paired validation, not scanner or model performance."""
import json, statistics, time
from test_overlap_coverage import C, ENGINE, example, entry
from overlap_coverage import coverage
from resumable_overlap import decode

def baseline(entries):
    p=[decode(e[3]) for e in entries]
    return (len(p), sum(len(set(x["exact"])|set(x["numeric"])) for x in p))

def candidate(entries):
    r=coverage(C,ENGINE,entries)
    return r["complete_sources"],r["combined_rejected"]

def classify(fn,es):
    try:return fn(es)
    except ValueError:return None

def main():
    a,b=example()
    partial=entry(1,[{"text":"5 6"},{"prompt":C[0][1]}],1)
    alias=entry(1,[{"prompt":C[0][1]},{"prompt":C[1][1]}])
    other=entry(1,[{}],candidates=C[::-1])
    invalid=b[:2]+("f"*64,b[3])
    cases=[([a,b],(2,3)),([a,partial],(1,3)),([a,alias],None),
           ([a,other],None),([a,invalid],None),
           ([a],(1,2))]
    fns=(baseline,candidate); scores={}; times={f.__name__:[] for f in fns}
    for f in fns:
        scores[f.__name__]=sum(classify(f,es)==exp for es,exp in cases)
    for i in range(120):
        for f in fns[::(-1 if i%2 else 1)]:
            t=time.perf_counter_ns()
            for es,_ in cases:classify(f,es)
            times[f.__name__].append((time.perf_counter_ns()-t)/1e6)
    print(json.dumps({"cases":len(cases),"correct":scores,"rounds":120,
        "ms_per_suite":{k:{"p50":statistics.median(v),"p95":sorted(v)[113]} for k,v in times.items()},
        "scope":"synthetic tip aggregation only; baseline omits validation; no scanner speed or model quality claim"},sort_keys=True))
if __name__=="__main__":main()
