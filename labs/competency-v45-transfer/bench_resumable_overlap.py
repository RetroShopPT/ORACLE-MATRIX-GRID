"""Public synthetic comparison of interrupted scans; no private data/model."""
import json
from time import perf_counter_ns
from statistics import median
from paired_run import percentile
from numeric_overlap import Screen
from resumable_overlap import Snapshot, encode, digest, decode
from bench_numeric_overlap import fixtures

def benchmark(rounds=15):
    c,rows,wanted=fixtures()
    # Unique physical records; repeated operand patterns deliberately exercise
    # deduplication. No claim these are distinct learning exercises.
    source=b"".join(encode(dict(rows[i%len(rows)],sequence=i+100000)) for i in range(12000))
    lines=source.splitlines(); cut=8192; batch=4096
    def parent():
        abandoned=Screen(c)
        for line in lines[:cut]:abandoned.add(decode(line))
        # No persisted state in the previous one-shot driver.
        final=Screen(c)
        for line in lines:final.add(decode(line))
        return final.rows,final.exact,final.numeric,abandoned.rows+final.rows
    def candidate():
        snap=Snapshot(source,0,"a"*64,c)
        p=None;tip=None;processed=0
        for _ in range(2):
            r=snap.advance(p,tip=tip,max_lines=batch)
            processed+=r["rows"]-(decode(p)["rows"] if p else 0)
            p=encode(r);tip=digest(p)
        # Reconstruct a fresh snapshot/session, retain only the committed tip.
        r=Snapshot(source,0,"a"*64,c).advance(p,tip=tip,max_lines=batch)
        assert r["complete"]
        processed+=r["rows"]-decode(p)["rows"]
        return r["rows"],set(r["exact"]),set(r["numeric"]),processed
    times=[[],[]]; outcomes=[parent(),candidate()]
    assert outcomes[0][:3]==outcomes[1][:3]
    assert outcomes[0][1]|outcomes[0][2]==wanted
    for i in range(rounds):
        for j in ((0,1) if i%2==0 else (1,0)):
            t=perf_counter_ns();result=(parent if j==0 else candidate)()
            times[j].append((perf_counter_ns()-t)/1e6)
            assert result==outcomes[j]
    return {"rounds_per_arm":rounds,"synthetic_rows":len(lines),"interruption_after_rows":cut,
            "rows_processed_including_abandoned":{"parent":outcomes[0][3],"candidate":outcomes[1][3]},
            "exact_set_identical":True,"numeric_set_identical":True,
            "rejected":len(wanted),"ms_including_restart":{"parent":{"p50":round(median(times[0]),6),"p95":round(percentile(times[0],.95),6)},"candidate":{"p50":round(median(times[1]),6),"p95":round(percentile(times[1],.95),6)}},
            "receipt_serialization_included":True,"disk_fsync_included":False,
            "synthetic_only":True,"clearance":False,"training":False,"model_evaluated":False}
if __name__=="__main__":print(json.dumps(benchmark(),indent=2,sort_keys=True))
