"""Measure read-only prefix checks on the same 64 synthetic filesystem states."""
import json
import math
import platform
import statistics
import tempfile
import time
from pathlib import Path
from hourly_prefix_readback import inspect_batch_prefix, Conflict
from hourly_pending_prefix import PendingEvidenceError
from test_hourly_prefix_readback import naive_hour_only, snapshot, window
from test_hourly_batch_replay import fixture, digest
from publish_once import publish_json_once


def run(rounds=15):
    hours=window()
    result={"scope":"synthetic_read_only_prefix","rounds":rounds,"cases":64,
            "python":platform.python_version(),"machine":platform.machine(),
            "system":platform.system(),"grid_job":False,"model_learning":False,
            "baseline":"diagnostic_hour_files_only_not_production","metrics":{}}
    with tempfile.TemporaryDirectory() as d:
        cases=[]
        for mask in range(64):
            root=Path(d)/str(mask);p,plan,prior,entries,_=fixture(root)
            for i,(target,obj) in enumerate(entries):
                if mask & (1<<i):publish_json_once(target,obj)
            n=mask.bit_count()
            expected=hours[max(n-2,0):] if mask==(1<<n)-1 else None
            cases.append((root,p,plan,prior,expected,snapshot(root)))
        def base(c):return naive_hour_only(c[0],c[2],hours,{})
        def cand(c):return inspect_batch_prefix(c[0],c[1],hours,expected_plan_sha256=digest(c[2]),
            expected_prior_sha256=c[3],receipt_claims={})["pending_hours"]
        funcs={"baseline":base,"candidate":cand}
        for i in range(rounds):
            for name in (list(funcs) if i%2==0 else list(reversed(funcs))):
                exact=false_accept=false_reject=wrong_suffix=0
                t=time.perf_counter_ns()
                for case in cases:
                    expected=case[4]
                    try:value=funcs[name](case)
                    except (Conflict,PendingEvidenceError):value=None
                    exact+=value==expected
                    false_accept+=value is not None and expected is None
                    false_reject+=value is None and expected is not None
                    wrong_suffix+=value is not None and expected is not None and value!=expected
                ms=(time.perf_counter_ns()-t)/1e6
                m=result["metrics"].setdefault(name,dict(exact=exact,false_accept=false_accept,
                        false_reject=false_reject,wrong_suffix=wrong_suffix,samples_ms=[]))
                assert (exact,false_accept,false_reject,wrong_suffix)==tuple(m[k] for k in ("exact","false_accept","false_reject","wrong_suffix"))
                m["samples_ms"].append(round(ms,6))
            for case in cases:assert snapshot(case[0])==case[5]
        for m in result["metrics"].values():
            m["p50_ms"]=statistics.median(m["samples_ms"])
            m["p95_ms"]=sorted(m["samples_ms"])[math.ceil(.95*rounds)-1]
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
