"""Paired synthetic publication benchmark, including actual fsync of new artifacts."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import statistics
import tempfile
import time

from hourly_batch_replay import resume_batch
from test_hourly_batch_replay import fixture, old_publish, digest, publish_json_once, encode

PINS={"hourly_bundle.py":"97ccda6f22f6f6b468f7f060c1090229a3d6dc8c2388b9b3ed230b395a985ed9",
      "publish_once.py":"efb5f8e10f9fe54168cb7496f30be63e45a1742ac63b13982b261f4c28b39205"}
def measure(samples):
    return {"p50_ms":round(statistics.median(samples),3),
            "p95_ms":round(sorted(samples)[math.ceil(.95*len(samples))-1],3)}

def trial(kind, cut, root):
    path,plan,prior,entries,anchor=fixture(root)
    for p,obj in entries[:cut]:publish_json_once(p,obj)
    old_bytes=[(p,p.read_bytes(),p.stat().st_ino,p.stat().st_mtime_ns) for p,_ in entries[:cut]]
    anchor_hash=hashlib.sha256(anchor.read_bytes()).hexdigest()
    start=time.perf_counter_ns()
    complete=False; blocked=False
    if kind=="baseline":
        try:old_publish(entries); complete=True
        except FileExistsError:blocked=True
    else:
        r=resume_batch(root,path,expected_plan_sha256=digest(plan),expected_prior_sha256=prior)
        complete=r["verified"]
        assert r["prefix_adopted"]==cut
        assert r["states"][:cut]==["adopted"]*cut
    elapsed=(time.perf_counter_ns()-start)/1e6
    actual=sum(p.exists() for p,_ in entries)
    for p,data,ino,mtime in old_bytes:
        assert (p.read_bytes(),p.stat().st_ino,p.stat().st_mtime_ns)==(data,ino,mtime)
    assert hashlib.sha256(anchor.read_bytes()).hexdigest()==anchor_hash
    if complete:
        assert all(p.read_bytes()==encode(obj) for p,obj in entries)
    return elapsed,complete,blocked,actual,actual-cut

def run(rounds):
    here=Path(__file__).parent
    for name,pin in PINS.items():
        assert hashlib.sha256((here/name).read_bytes()).hexdigest()==pin
    out={"environment":{"system":platform.system(),"arch":platform.machine(),
                        "python":platform.python_version(),"grid_node":False},
         "parent_dependencies_sha256":PINS,
         "rounds":rounds,"hours":4,"artifacts":6,"scenarios":{}}
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp); n=0
        for cut in range(7):
            results={k:[] for k in ("baseline","candidate")}
            for i in range(rounds):
                order=("baseline","candidate") if i%2==0 else ("candidate","baseline")
                for k in order:
                    n+=1;results[k].append(trial(k,cut,base/str(n)))
            scenario={}
            for k,rs in results.items():
                sample=rs[0][1:];assert all(x[1:]==sample for x in rs)
                scenario[k]=dict(measure([x[0] for x in rs]),verified=sample[0],
                    refused=sample[1],artifacts_present=sample[2],new_writes=sample[3],
                    trials=len(rs))
            out["scenarios"][str(cut)]=scenario
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--rounds",type=int,default=15)
    a=p.parse_args()
    if not __debug__ or not 1<=a.rounds<=25:p.error("bounded rounds with asserts")
    print(json.dumps(run(a.rounds),indent=2,sort_keys=True))
