"""Synthetic full-chain vs last-link verification. No live reports or paths."""
import argparse
import datetime as dt
import hashlib
import json
import platform
import statistics
import math
import time

START = dt.datetime(2000,1,1,17,tzinfo=dt.timezone.utc)
N = 16
METRICS = ("jobs","updates","latency")
HOURS = [(START+dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H") for i in range(N)]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":")).encode()


def fixture():
    records = []
    for i,h in enumerate(HOURS):
        obj = {"schema":1,"closed_hour_utc":h, "closed_hour_metrics":dict.fromkeys(METRICS),
               "hour"+h[-2:]+"_observed":False,"hour"+h[-2:]+"_reconstruction_pending":True}
        if i:
            obj["previous_pending"] = {"closed_hour_utc":HOURS[i-1],
                                       "sha256":sha(records[-1])}
        records.append(encode(obj))
    return records


def last_link_only(records, first_sha, tip_sha):
    # Reproduce a deliberately limited last-link check, not a claim about a
    # deployed verifier. It authenticates only the tip and predecessor bytes.
    try:
        return (sha(records[-1])==tip_sha and
                json.loads(records[-1])["previous_pending"]["sha256"]==sha(records[-2]))
    except (IndexError, ValueError, KeyError, TypeError):
        return False


def variants(records):
    # All variants preserve the original endpoint pins. Include every single
    # interior mutation/deletion and adjacent swap, plus repeated insertion.
    result = []
    for i in range(len(records)):
        obj=json.loads(records[i])
        obj["synthetic_mutation"]=i
        changed=records.copy(); changed[i]=encode(obj)
        result.append(("mutation",changed))
        result.append(("deletion",records[:i]+records[i+1:]))
        result.append(("insertion",records[:i]+[records[i]]+records[i:]))
    for i in range(len(records)-1):
        changed=records.copy(); changed[i],changed[i+1]=changed[i+1],changed[i]
        result.append(("swap",changed))
    return result


def compare(rounds, baseline_only):
    raw=fixture()
    first,tip=sha(raw[0]),sha(raw[-1])
    arms={"last_link_only":last_link_only}
    if not baseline_only:
        from pending_chain import verify_pending_window, PendingChainError
        def candidate(records,first_sha,tip_sha):
            try:
                verify_pending_window(records, first_hour=HOURS[0],last_hour=HOURS[-1],
                     first_sha256=first_sha,tip_sha256=tip_sha,required_metrics=METRICS)
                return True
            except PendingChainError:
                return False
        arms["full_chain"]=candidate
    out={"environment":{"system":platform.system(),"arch":platform.machine(),
                        "python":platform.python_version(),"grid_node":False},
         "fixture_manifest_sha256":sha(encode([sha(x) for x in raw])),
         "records":len(raw),"rounds":rounds,"arms":{}}
    cases=variants(raw)
    for name,fn in arms.items():
        by_kind={}
        for kind,bad in cases:
            row=by_kind.setdefault(kind,{"tested":0,"rejected":0})
            row["tested"]+=1
            row["rejected"]+=not fn(bad,first,tip)
        out["arms"][name]={"valid_accepted":fn(raw,first,tip),
            "corrupt_cases":len(cases),"corrupt_rejected":sum(v["rejected"] for v in by_kind.values()),
            "by_kind":by_kind}
    timings={name:[] for name in arms}
    for i in range(rounds):
        names=list(arms)
        for name in names if i%2==0 else names[::-1]:
            # Same in-memory fixture, 100 validations per measured batch.
            start=time.perf_counter_ns()
            for _ in range(100):
                assert arms[name](raw,first,tip)
            timings[name].append((time.perf_counter_ns()-start)/100/1e6)
    for name,samples in timings.items():
        out["arms"][name].update(p50_ms=round(statistics.median(samples),6),
              p95_ms=round(sorted(samples)[math.ceil(.95*len(samples))-1],6))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rounds",type=int,default=21)
    p.add_argument("--baseline-only",action="store_true")
    args=p.parse_args()
    if not __debug__ or not 1<=args.rounds<=31:
        p.error("assertions and bounded rounds required")
    print(json.dumps(compare(args.rounds,args.baseline_only),indent=2,sort_keys=True))
