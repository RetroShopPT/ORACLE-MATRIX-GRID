"""Paired synthetic baseline vs continuation; no evaluator invocation."""
from pathlib import Path
import json
import math
import sys
import tempfile
import time
from test_continuation import fixture, legacy_allows
import continuation as c

NEGATIVE = [
    lambda o:o.update(status="evaluated",model_evaluated=True,completed_pairs=68),
    lambda o:o.update(model_loaded=True),
    lambda o:o.update(completed_pairs=1),
    lambda o:o.update(lease_acquired=True),
    lambda o:o.update(lease_errno=2),
    lambda o:o.update(lease_label="coordinator"),
    lambda o:o.update(holdout_sha256="0"*64),
    lambda o:o.update(promoted=True),
]


def bench(parent):
    counts={k:dict(eligible=0,rejected=0,unexpected=0) for k in ("baseline","candidate")}
    elapsed={k:[] for k in counts}
    for i, change in enumerate([None]*8+NEGATIVE):
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            args=fixture(Path(tmp),change)
            raw=(args[0]/c.RESULT).read_bytes()
            for v in (("baseline","candidate") if i%2==0 else ("candidate","baseline")):
                t=time.perf_counter_ns()
                if v=="baseline":
                    allowed=legacy_allows(args[0])
                else:
                    try:
                        dst, receipt=c.prepare(*args,predecessor_finished=True)
                        assert dst==c.verify_ready(*args,predecessor_finished=True)
                        allowed=True
                    except ValueError:
                        allowed=False
                elapsed[v].append((time.perf_counter_ns()-t)/1e6)
                counts[v]["eligible" if allowed else "rejected"]+=1
                counts[v]["unexpected"]+=int(allowed!=(change is None))
                assert (args[0]/c.RESULT).read_bytes()==raw
    return dict(cases=16,expected_eligible=8,expected_reject=8,counts=counts,
                ms={k:{"p50":round(sorted(a)[math.ceil(len(a)*.5)-1],4),
                       "p95":round(sorted(a)[math.ceil(len(a)*.95)-1],4)} for k,a in elapsed.items()},
                scope="baseline name existence versus prepared and readback successor; distinct work, no speedup claim")


if __name__=="__main__":
    print(json.dumps(bench(Path(sys.argv[1])),sort_keys=True))
