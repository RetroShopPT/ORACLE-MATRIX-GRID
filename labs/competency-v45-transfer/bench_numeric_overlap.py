"""Public synthetic QA. No real corpus or holdout content."""
from numeric_overlap import Screen, normalized, word_carry
from time import perf_counter_ns
from statistics import median
from paired_run import percentile
import json

def fixtures():
    candidates=[];records=[];expected=set()
    # Disjoint intended low-word pairs; use random-looking but explicit
    # nonoverlapping numbers; structured integer negatives do not match.
    for i in range(120):
        a=10000+i;b=40000+i
        cid=str(i);p=f"ADD.W D0={a} D1={b}; C?"
        candidates.append((cid,p,a,b))
        mode=i%6
        if mode==0: row={"prompt":p}
        elif mode==1:row={"question":f"$ABCD{b:04X} $0123{a:04X}"}
        elif mode==2:row={"operands":[0x10000+b,0x20000+a]}
        elif mode==3:row={"prompt":f"{b-65536} {a}"}
        elif mode==4:row={"operands":[a,50000+i]}
        else:row={"operands":[30000+i,b]}
        records.append(row)
        if mode<4:expected.add(cid)
    return candidates,records,expected

def baseline(candidates,records):
    index={normalized(p):cid for cid,p,*_ in candidates}
    return {index[normalized(r["prompt"])] for r in records
            if type(r.get("prompt")) is str and normalized(r["prompt"]) in index}

def candidate(candidates,records):
    screen=Screen(candidates)
    for r in records:screen.add(r)
    return screen.rejected()

def counts(found,expected,n):
    return dict(correct=n-len(found^expected),false_accept=len(expected-found),
                false_reject=len(found-expected),detected=len(found&expected))

def run(rounds=120):
    c,r,e=fixtures();times=[[],[]];results=[baseline(c,r),candidate(c,r)]
    assert results[1]==e
    for i in range(rounds):
        for arm in ((0,1) if i%2==0 else (1,0)):
            t=perf_counter_ns();found=(baseline if arm==0 else candidate)(c,r)
            times[arm].append((perf_counter_ns()-t)/1e6)
            assert found==results[arm]
    return dict(synthetic_candidates=len(c),synthetic_records=len(r),known_overlap=len(e),
      rounds_per_arm=rounds,counts={a:counts(v,e,len(c)) for a,v in zip(("baseline","candidate"),results)},
      ms_per_same_scan={a:dict(p50=round(median(v),6),p95=round(percentile(v,.95),6)) for a,v in zip(("baseline","candidate"),times)},
      model_evaluated=False,training=False,clearance=False)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
