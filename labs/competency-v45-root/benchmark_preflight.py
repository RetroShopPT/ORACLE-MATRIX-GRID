"""Compare the deployed verifier vs preflight with identical synthetic fixtures.
Pass an explicit path to the artifact-lineage baseline module.
"""
import argparse,importlib.util,json,statistics,tempfile,time
from pathlib import Path
from root_preflight import identify
from test_root_preflight import CASES, SCOPE, make

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("baseline",type=Path);a=p.parse_args()
    spec=importlib.util.spec_from_file_location("baseline",a.baseline)
    old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
    rows=[];times={"baseline":[],"preflight":[]}
    for case,expected in CASES.items():
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);run,pin=make(r,case)
            for _ in range(5):
                t=time.perf_counter_ns();b=old.verify_chain(r,run)["status"]=="verified";times["baseline"].append((time.perf_counter_ns()-t)/1e6)
                t=time.perf_counter_ns();c=identify(r,run,pin,SCOPE)["status"]=="verified_artifact_lineage";times["preflight"].append((time.perf_counter_ns()-t)/1e6)
            rows.append(dict(case=case,expected=expected,baseline=b,preflight=c))
    print(json.dumps(dict(cases=len(rows),baseline_correct=sum(x["baseline"]==x["expected"] for x in rows),
         preflight_correct=sum(x["preflight"]==x["expected"] for x in rows),
         baseline_false_accepts=sum(x["baseline"] and not x["expected"] for x in rows),
         preflight_false_accepts=sum(x["preflight"] and not x["expected"] for x in rows),
         p50_ms={k:round(statistics.median(v),3) for k,v in times.items()},
         rows=rows)))
    assert all(x["expected"]==x["preflight"] for x in rows)
if __name__=="__main__":main()
