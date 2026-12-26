"""Fixed synthetic paired observer benchmark; no model or external inputs."""
import json
import time
from test_completion_diagnostics import FIXTURES, legacy, observe
from paired_run import percentile

def bench(repeats=1000, rounds=11):
    times={"legacy":[],"diagnostic":[]}
    for i in range(rounds):
        for arm in (("legacy","diagnostic") if i%2==0 else ("diagnostic","legacy")):
            fn=legacy if arm=="legacy" else observe
            start=time.perf_counter_ns()
            checksum=0;complete=0;codes=set()
            for _ in range(repeats):
                for seq,expected in FIXTURES:
                    out=fn(seq)
                    ev,n=out[:2];checksum+=n;complete+=int(ev["complete"])
                    if arm=="diagnostic":
                        assert out[2]==expected;codes.add(out[2])
            times[arm].append((time.perf_counter_ns()-start)/1e6)
            assert checksum==repeats*sum(legacy(s)[1] for s,_ in FIXTURES)
            assert complete==repeats*sum(legacy(s)[0]["complete"] for s,_ in FIXTURES)
            assert len(codes)==(7 if arm=="diagnostic" else 0)
    return {"unique_cases":len(FIXTURES),"repeat_calls_per_arm_per_round":len(FIXTURES)*repeats,
            "rounds":rounds,"legacy_reason_categories":0,"diagnostic_reason_categories":7,
            "unmodified_completion_and_token_counts":True,
            "timing_ms_per_round":{a:{k:round(percentile(v,p),3) for k,p in (("p50",.5),("p95",.95))} for a,v in times.items()}}

if __name__=="__main__":
    print(json.dumps(bench(),sort_keys=True))
