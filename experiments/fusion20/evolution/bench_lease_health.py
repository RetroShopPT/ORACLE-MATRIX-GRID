"""Synthetic diagnostic comparison; not an inference or GRID dispatch benchmark."""
import itertools
import json
import math
import re
import statistics
import time
from collections import Counter

from lease_health import summarize
from test_lease_health import START, fixture


def old_counts(records):
    # The historical hourly projection records status counts, not streaks.
    return Counter(row.get("status") for row in records)


def measure(fn, batches):
    out=[]
    for batch in batches:
        start=time.perf_counter_ns()
        for rows in batch:
            fn(rows)
        out.append((time.perf_counter_ns()-start)/len(batch)/1000)
    return dict(p50_us=round(statistics.median(out),3),
                p95_us=round(sorted(out)[math.ceil(.95*len(out))-1],3))


def main():
    # Synthetic decision witness only: >=6 trailing lock deferrals.
    # This threshold is NOT added to any operational policy.
    baseline_fp=baseline_fn=candidate_errors=positives=0
    patterns=0
    for p in map("".join,itertools.product("LP",repeat=12)):
        rows=fixture(p)
        expected=bool(re.search("L{6,}$",p))
        old=old_counts(rows)["deferred"]>=6
        new=summarize(START,START+12,rows)["trailing_lock_run"]>=6
        baseline_fp+=old and not expected
        baseline_fn+=expected and not old
        candidate_errors+=new!=expected
        positives+=expected
        patterns+=1
    # Keep batches, interpreter and input identical. This measures CPU paths only;
    # candidate performs additional validation that the baseline never does.
    rows=fixture(("LLLLLLPPPLLP"*6))
    batches=[[rows]*500 for _ in range(20)]
    baseline=measure(old_counts,batches)
    candidate=measure(lambda r:summarize(START,START+len(r),r),batches)
    print(json.dumps(dict(patterns=patterns,positives=positives,
        baseline_count_proxy_false_positives=baseline_fp,
        baseline_count_proxy_false_negatives=baseline_fn,
        candidate_errors=candidate_errors,baseline=baseline,candidate=candidate,
        timing_batches=20,windows_per_batch=500,slots_per_window=len(rows)),sort_keys=True))


if __name__=="__main__":
    main()
