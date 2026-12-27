"""Public synthetic integrity comparison, no dataset or inference."""
import json
from time import perf_counter_ns
from statistics import median
from resumable_overlap import decode, encode, digest
from test_overlap_journal import fixture,baseline
from overlap_journal import verify_journal

def run(rounds=120):
    s,rs,tip=fixture()
    q=decode(rs[-1]);q["rows"]-=1;z=encode(q)
    p=decode(rs[-1]);prev=decode(rs[-2]);k="exact" if prev["exact"] else "numeric";p[k]=[];bad=encode(p)
    cases=[(rs,tip,True),(rs[-1:],tip,False),([rs[0],rs[2]],tip,False),([rs[1],rs[0],rs[2]],tip,False),([rs[0],rs[0],rs[1],rs[2]],tip,False),([rs[0]+b" ",rs[1],rs[2]],tip,False),(rs[:-1]+[z],digest(z),False),(rs[:-1]+[bad],digest(bad),False)]
    def invoke(which,chain,h):
        try:
            if which:verify_journal(s,chain,h)
            else:baseline(s,chain,h)
            return True
        except ValueError:return False
    expected=[c[2] for c in cases];times=[[],[]];valid_times=[[],[]]
    results=[[invoke(k,c,h) for c,h,_ in cases] for k in (0,1)]
    assert results==[[True]*8,expected]
    for i in range(rounds):
        for k in (0,1) if i%2==0 else (1,0):
            t=perf_counter_ns();r=[invoke(k,c,h) for c,h,_ in cases];times[k].append((perf_counter_ns()-t)/1e6)
            assert r==results[k]
            t=perf_counter_ns();assert invoke(k,rs,tip);valid_times[k].append((perf_counter_ns()-t)/1e6)
    def stat(x):return dict(p50=round(median(x),6),p95=round(sorted(x)[(95*len(x)+99)//100-1],6))
    return dict(rounds=rounds,cases=len(cases),valid_journals=1,invalid_journals=7,baseline_invalid_rejected=0,candidate_invalid_rejected=7,valid_preserved=True,ms_per_eight_cases={"baseline":stat(times[0]),"candidate":stat(times[1])},ms_valid_journal={"baseline":stat(valid_times[0]),"candidate":stat(valid_times[1])},synthetic_only=True,clearance=False)
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,indent=2))
