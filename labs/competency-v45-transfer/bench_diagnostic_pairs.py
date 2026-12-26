"""Small CPU-only paired-path comparison; no model, holdout or raw records."""
import json
import time
from paired_run import percentile
from test_diagnostic_pairs import controls, original, run
from completion_diagnostics import CODES

def bench(repeats=150, rounds=9):
    rows=controls()
    expected=original(rows)
    funcs={"reference":lambda:original(rows),"adapter_off":lambda:run(rows),
           "adapter_on":lambda:run(rows,diagnostics=True)}
    timings={k:[] for k in funcs}
    variants=tuple(funcs)
    for i in range(rounds):
        order=variants[i%len(variants):]+variants[:i%len(variants)]
        for k in order:
            start=time.perf_counter_ns()
            for _ in range(repeats):
                got=funcs[k]()
                reasons=got.pop("completion_reasons",None)
                assert got==expected
                if k=="adapter_on":
                    assert all(v=={c:1 for c in CODES} for a in reasons.values() for v in a.values())
                else:
                    assert reasons is None
            timings[k].append((time.perf_counter_ns()-start)/1e6)
    return dict(unique_rows=len(rows),sequences_per_pair=2*len(rows),
                pairs_per_arm_per_round=repeats,rounds=rounds,
                scores_timing_and_token_counts_identical=True,
                reference_reason_categories=0,adapter_reason_categories=7,
                timing_ms_per_round={k:{s:round(percentile(v,p),3) for s,p in (("p50",.5),("p95",.95))}
                                     for k,v in timings.items()},
                scope="synthetic paired path incl. scoring/verification, not inference")

if __name__=="__main__":
    print(json.dumps(bench(),sort_keys=True))
