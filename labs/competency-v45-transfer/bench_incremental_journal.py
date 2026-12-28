"""Measure repeated journal prefix validation, not matching/inference/I/O."""
import json,statistics,time
from resumable_overlap import Snapshot,encode,digest
from overlap_journal import verify_journal
from incremental_journal import IncrementalJournal

C=[("a","carry 1 2",1,2),("b","carry 65535 1",65535,1)]
def fixture():
    raw=b"".join(b"\n" if i%7==0 else encode({"text":"0xFFFF 1" if i%11==0 else "1 2"}) for i in range(60000))
    s=Snapshot(raw,0,"a"*64,C);rs=[];p=tip=None
    while True:
        q=s.advance(p,tip=tip,max_lines=4096);p=encode(q);tip=digest(p);rs.append((p,tip))
        if q["complete"]:return s,rs

def baseline(s,rs):
    return [verify_journal(s,[p for p,_ in rs[:i+1]],tip) for i,(_,tip) in enumerate(rs)]

def candidate(s,rs):
    v=IncrementalJournal(s)
    r=[v.append(p,tip) for p,tip in rs]
    # independent full journal validation at final boundary
    assert r[-1]==verify_journal(s,[p for p,_ in rs],rs[-1][1])
    return r

def main():
    s,rs=fixture();assert baseline(s,rs)==candidate(s,rs)
    fns=(baseline,candidate);times={f.__name__:[] for f in fns}
    for i in range(25):
        for f in fns[::(-1 if i%2 else 1)]:
            t=time.perf_counter_ns();ret=f(s,rs);times[f.__name__].append((time.perf_counter_ns()-t)/1e6)
            assert ret[-1]["complete"] and ret[-1]["next_line"]==60000
    print(json.dumps({"physical_lines":len(s.lines),"receipts":len(rs),"rounds":25,"prefix_results_identical":True,
        "line_visits":{"baseline":sum(x["next_line"] for x in baseline(s,rs)),"candidate_including_final_full_verification":2*len(s.lines)},
        "ms_per_journal":{"baseline":{"p50":statistics.median(times["baseline"]),"p95":sorted(times["baseline"])[23]},
            "candidate":{"p50":statistics.median(times["candidate"]),"p95":sorted(times["candidate"])[23]}},
        "scope":"synthetic in-memory journal verification only; source parsing, hashing, I/O and matching not timed"},sort_keys=True))
if __name__=="__main__":main()
