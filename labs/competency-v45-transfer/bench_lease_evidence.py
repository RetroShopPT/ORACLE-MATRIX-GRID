"""Synthetic errors, exercised through the exact acquisition wrapper."""
from contextlib import contextmanager
import errno
import json
from time import perf_counter_ns
from statistics import median
import preflight_baseline as baseline
import preflight as candidate

# Simulated Windows error objects, not actual Windows measurements.
CASES = (
    (errno.EACCES, 5, "windows_access_denied"),
    (errno.EACCES, 32, "windows_sharing_violation"),
    (errno.EACCES, 33, "windows_lock_violation"),
    (errno.EACCES, None, "access_or_lock_ambiguous"),
    (errno.ENOENT, 2, "windows_file_not_found"),
    (errno.ENOENT, 3, "windows_path_not_found"),
    (errno.ENOENT, None, "not_found"),
    (errno.EBADF, 6, "windows_invalid_handle"),
    (errno.EINVAL, 87, "windows_invalid_parameter"),
    (errno.EAGAIN, None, "would_block_or_again"),
    (errno.EACCES, 12345, "windows_other"),
    (None, None, "unspecified_os_error"),
)

def fixture(number, win):
    e=OSError(number,"synthetic-private-marker")
    if win is not None:e.winerror=win
    return e

def invoke(mod, number, win):
    @contextmanager
    def acquire(_):
        raise fixture(number,win)
        yield
    try:
        with mod.labeled_leases([("worker","synthetic")],acquire):
            raise AssertionError("lease bypass")
    except mod.LeaseUnavailable as e:
        assert e.label=="worker" and e.errno==number
        assert "synthetic-private-marker" not in str(e)
        return (e.errno,) if mod is baseline else (e.errno,e.evidence["winerror"],e.evidence["category"])

def run(rounds=120):
    a=[invoke(baseline,n,w) for n,w,_ in CASES]
    b=[invoke(candidate,n,w) for n,w,_ in CASES]
    assert all(v==(n,w,c) for v,(n,w,c) in zip(b,CASES))
    # Count distinct pairs of required categories that old report cannot
    # distinguish. Not a claim that the old observer misdiagnosed them.
    collisions=[(i,j) for i in range(len(CASES)) for j in range(i)
                if CASES[i][2]!=CASES[j][2] and a[i]==a[j]]
    new_collisions=sum(b[i]==b[j] for i,j in collisions)
    times={False:[],True:[]}
    for i in range(rounds):
        for mode in ((False,True) if i%2==0 else (True,False)):
            mod=candidate if mode else baseline
            t=perf_counter_ns()
            res=[invoke(mod,n,w) for n,w,_ in CASES]
            times[mode].append((perf_counter_ns()-t)/1e6)
            assert res==(b if mode else a)
    def pct95(v):return sorted(v)[(95*len(v)+99)//100-1]
    return dict(cases=len(CASES),candidate_categories_correct=len(CASES),
                baseline_distinct_reports=len(set(a)),candidate_distinct_reports=len(set(b)),
                baseline_indistinguishable_category_pairs=len(collisions),
                candidate_indistinguishable_category_pairs=new_collisions,
                rounds=rounds,ms_per_12_failed_acquisitions={str(k):{"p50":round(median(v),6),"p95":round(pct95(v),6)} for k,v in times.items()},
                native_windows_execution=False,model_evaluated=False,policy_changed=False)

if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
