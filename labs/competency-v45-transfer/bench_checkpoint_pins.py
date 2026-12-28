"""Isolated subprocess interruption/recovery comparison, no live data."""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from checkpoint_pins import capture_pin, recover_pinned
from resumable_overlap import Snapshot, encode, digest, decode
from resume_directory import qualify_directory
from result_publication.publish_once import publish_json_once
from test_overlap_journal import fixture
from test_resume_directory import write_case

RUN="1"*64
CASES={
    # chunk count, persisted pins, aggregate present, complete source, desired
    "empty":(0,0,False,False,"resume"),
    "orphan_first":(1,0,False,False,"blocked"),
    "pin1":(1,1,False,False,"resume"),
    "orphan_second":(2,1,False,False,"blocked"),
    "pin2":(2,2,False,False,"resume"),
    "aggregate2":(2,2,True,False,"resume"),
    "complete_pin":(1,1,False,True,"complete"),
    "complete_aggregate":(1,1,True,True,"complete"),
    "mutated_chunk":(2,2,True,False,"blocked"),
}

def model(complete=False):
    s,rs,_=fixture()
    if complete:
        s=Snapshot(b"",0,"a"*64,s.candidates)
        rs=[encode(s.advance())]
    return s,rs

def roots(root):
    j,a=root/"journal",root/"authority"
    j.mkdir();a.mkdir()
    return j,a

def write_prefix(root, count, pins, aggregate, complete):
    s,rs=model(complete)
    j,a=roots(root)
    manifest=write_case(j,s,[])["manifest_sha256"]
    kw=dict(run_sha256=RUN,manifest_sha256=manifest)
    # This fixture emulates the caller's independent plan, not journal
    # discovery. It is persisted before any receipt.
    publish_json_once(root/"plan.json",kw)
    for n in range(1,count+1):
        p=j/f"chunk-{n:04}.json"
        q=decode(rs[n-1])
        rr=publish_json_once(p,q)
        assert rr["sha256"]==digest(rs[n-1])==digest(p.read_bytes())
        if n<=pins:
            capture_pin(s,j,a,verified_count=n,verified_tip=rr["sha256"],**kw)
    if aggregate:
        publish_json_once(root/"aggregate.json",dict(trusted_count=count,
            trusted_tip=digest(rs[count-1]) if count else None))
    return s,rs,kw

def child(path, case):
    n,p,a,c,_=CASES[case]
    write_prefix(Path(path),n,p,a,c)
    # Abrupt process termination after the selected publication boundary.
    os._exit(17)

def classify(root,s,kw,mode):
    try:
        if mode=="aggregate_only":
            # PR74 can use a previous aggregate readback, but cannot infer a
            # missing pin from journal data. Only plan count zero is known.
            p=root/"aggregate.json"
            pins=decode(p.read_bytes()) if p.is_file() else dict(trusted_count=0,trusted_tip=None)
            prefix=qualify_directory(s,root/"journal",manifest_sha256=kw["manifest_sha256"],**pins)
        else:
            prefix=recover_pinned(s,root/"journal",root/"authority",**kw)
        return ("complete" if prefix.next_name is None else "resume"),prefix
    except (ValueError,OSError):
        return "blocked",None

def metrics(values):
    ordered=sorted(values)
    return dict(p50_ms=round(statistics.median(ordered),6),
        p95_ms=round(ordered[(95*len(ordered)+99)//100-1],6))

def run():
    cases=[];results=[];a=[];b=[];wa=[];wb=[]
    with tempfile.TemporaryDirectory() as d:
        parent=Path(d).resolve()
        for case,(n,_,agg,c,expected) in CASES.items():
            root=parent/case;root.mkdir()
            result=subprocess.run([sys.executable,__file__,"child",str(root),case],
                capture_output=True,text=True,timeout=10)
            assert result.returncode==17,result.stderr
            s,rs=model(c);kw=decode((root/"plan.json").read_bytes())
            if case=="mutated_chunk":
                path=root/"journal"/"chunk-0001.json"
                path.write_bytes(path.read_bytes()+b" ")
            before={str(p.relative_to(root)):digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
            ref,_=classify(root,s,kw,"aggregate_only");cand,p=classify(root,s,kw,"per_checkpoint")
            assert cand==expected,(case,cand,expected)
            if cand=="resume" and n:
                assert encode(s.advance(p.previous,tip=p.tip,max_lines=40))==rs[n]
            assert before=={str(p.relative_to(root)):digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()}
            cases.append((root,s,kw,expected))
            results.append(dict(case=case,expected=expected,baseline=ref,candidate=cand))
        for i in range(100):
            for mode,values in ((("aggregate_only",a),("per_checkpoint",b)) if i%2==0 else (("per_checkpoint",b),("aggregate_only",a))):
                t=time.perf_counter_ns()
                for root,s,kw,expected in cases:
                    result,_=classify(root,s,kw,mode)
                    if mode=="per_checkpoint":assert result==expected
                values.append((time.perf_counter_ns()-t)/1e6)
        # Same three receipts and final aggregate, reference adds no per-pin
        # records. Measure full publication path, including readback.
        for i in range(25):
            for mode,values in ((("aggregate_only",wa),("per_checkpoint",wb)) if i%2==0 else (("per_checkpoint",wb),("aggregate_only",wa))):
                root=parent/f"write-{i}-{mode}";root.mkdir()
                t=time.perf_counter_ns()
                write_prefix(root,3,3 if mode=="per_checkpoint" else 0,True,False)
                values.append((time.perf_counter_ns()-t)/1e6)
        print(json.dumps(dict(cases=results,baseline_correct=sum(x["baseline"]==x["expected"] for x in results),
            candidate_correct=sum(x["candidate"]==x["expected"] for x in results),process_exits=len(results),
            continuation_bytes_equal=True,directory_hashes_unchanged=True,read_pairs=100,write_pairs=25,
            read_baseline=metrics(a),read_candidate=metrics(b),write_baseline=metrics(wa),write_candidate=metrics(wb),
            limitations="synthetic isolated filesystem; separate authority trust required; no atomic multi-file or power-loss claim, native/production validation pending"),sort_keys=True))
if __name__=="__main__":
    if len(sys.argv)>1:child(sys.argv[2],sys.argv[3])
    else:run()
