"""Synthetic paired comparison; baseline reproduces planned-suffix defect."""
import json, statistics, time, platform
from test_hourly_pending_prefix import case
from hourly_pending_prefix import remaining_pending_hours


def baseline(hours, planned_hashes, verified_readbacks, receipt_claims):
    # Previous oldest-first receipt unconditionally omitted the attempted hour.
    return hours[1:]


def measure():
    rows = [case(n,p,v,c) for n in range(1,17) for p in range(n+1)
            for v in range(p+1) for c in range(v+1)]
    expected = [[h for h in a[0] if h not in a[2]] for a in rows]
    metrics = {}
    funcs = {"baseline":baseline, "candidate":remaining_pending_hours}
    for key in funcs:
        output = [funcs[key](*a) for a in rows]
        metrics[key] = {"correct":sum(x==y for x,y in zip(output,expected)),
                        "false_skips":sum(len(set(y)-set(x)) for x,y in zip(output,expected)),
                        "false_pending":sum(len(set(x)-set(y)) for x,y in zip(output,expected)),
                        "milliseconds":[]}
    for r in range(15):
        for key in (("baseline","candidate") if r%2==0 else ("candidate","baseline")):
            t=time.perf_counter()
            output=[funcs[key](*a) for a in rows]
            elapsed=(time.perf_counter()-t)*1000
            assert sum(x==y for x,y in zip(output,expected))==metrics[key]["correct"]
            metrics[key]["milliseconds"].append(round(elapsed,6))
    for m in metrics.values():
        ts=m["milliseconds"]
        m["p50_ms"]=statistics.median(ts)
        m["p95_ms"]=sorted(ts)[-1]  # nearest rank with n=15
    return {"scope":"synthetic_cursor_only","rows":len(rows),"paired_rounds":15,
            "python":platform.python_version(),"machine":platform.machine(),
            "metrics":metrics,"model_learning":False,"native_grid":False}


if __name__=="__main__":
    print(json.dumps(measure(),sort_keys=True,indent=2))
