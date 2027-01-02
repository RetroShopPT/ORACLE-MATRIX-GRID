"""Same assembled payloads and references; no filesystem or production data."""
import json, statistics, time
from test_audit_checkpoint import cases, h
from audit_checkpoint import validate_experiment, CheckpointEvidenceError

def baseline(a, k):
    # Reproduce pre-assembly validation: the earlier object passed.
    earlier=dict(schema=1,experiment=dict(completed=k["expected_completed"],
        tip=k["verified_tip"],ordered_receipt_sha256=list(k["verified_receipts"])))
    validate_experiment(earlier,**k)
    return True

def candidate(a,k):
    validate_experiment(a,**k)
    return True

def compare():
    rows=list(cases())
    # Add valid checkpoints with distinct receipt identities; avoid all-invalid benchmark.
    for i in range(1,17):
        k=dict(expected_completed=20*i,expected_total=400,block_size=20,
               verified_receipts=[h((i,j)) for j in range(i)],verified_tip=h(("tip",i)))
        a=dict(schema=1,experiment=dict(completed=k["expected_completed"],
            tip=k["verified_tip"],ordered_receipt_sha256=k["verified_receipts"][:]))
        rows.append((True,a,k))
    out={}
    for fn in (baseline,candidate):
        durations=[]
        for _ in range(15):
            start=time.perf_counter()
            results=[]
            for good,a,k in rows:
                try: fn(a,k); accepted=True
                except CheckpointEvidenceError: accepted=False
                results.append((good,accepted))
            durations.append((time.perf_counter()-start)*1000)
        out[fn.__name__]=dict(cases=len(rows),correct=sum(g==r for g,r in results),
            false_accept=sum(not g and r for g,r in results),
            false_reject=sum(g and not r for g,r in results),
            p50_ms=statistics.median(durations),p95_ms=max(durations))
    return out
if __name__=="__main__":print(json.dumps(compare(),indent=2))
