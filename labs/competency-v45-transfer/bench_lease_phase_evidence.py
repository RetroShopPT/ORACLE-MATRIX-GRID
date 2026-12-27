import json
from time import perf_counter_ns
from statistics import median
from test_lease_phase_evidence import invoke, phase_map, lock_fixture
from lease_phase_evidence import acquisition_phase

def run(rounds=120):
    cases=("path_check","file_open","byte_lock","flock","unmapped")
    fn=lock_fixture.__wrapped__; mapping=phase_map(fn)
    errors=[invoke(p) for p in cases]
    assert len({e.errno for e in errors})==1
    expected=list(cases[:4])+["unknown"]
    a=lambda e:"unknown"
    b=lambda e:acquisition_phase(e,fn,mapping)
    times=[[],[]]
    for i in range(rounds):
        for k in (0,1) if i%2==0 else (1,0):
            t=perf_counter_ns()
            values=[(a,b)[k](e) for e in errors]
            times[k].append((perf_counter_ns()-t)/1e6)
            assert values==(["unknown"]*5 if k==0 else expected)
    def stats(x):return {"p50":round(median(x),6),"p95":round(sorted(x)[(95*len(x)+99)//100-1],6)}
    return {"scope":"synthetic tracebacks, not native lock contention or inference","rounds":rounds,"cases":len(cases),"baseline_mapped":0,"candidate_mapped":4,"unknown_preserved":1,"ms_per_five":dict(baseline=stats(times[0]),candidate=stats(times[1]))}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
