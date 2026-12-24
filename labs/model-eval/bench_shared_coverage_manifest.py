"""Synthetic diagnostic: same report files, parser and comparator, no inference."""
import argparse
import importlib.util
import json
from pathlib import Path
import math
import statistics
import tempfile
import time
from unittest.mock import patch

import compare_reports as candidate
from test_comparison_contract import fixture,TEST_PIN

def load_baseline(path):
    spec=importlib.util.spec_from_file_location("baseline_compare_reports",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def summarize(values):
    return {"p50_us":round(statistics.median(values)/1000,3),
            "p95_us":round(sorted(values)[math.ceil(len(values)*.95)-1]/1000,3)}

def measure(mod, paths):
    t=time.perf_counter_ns()
    result=mod.compare(*(mod.load_report(p) for p in paths),
                       expected_suite_sha256=TEST_PIN)
    return time.perf_counter_ns()-t,result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",required=True,type=Path)
    parser.add_argument("--pairs",type=int,default=2000,choices=range(100,10001))
    args=parser.parse_args()
    base=load_baseline(args.baseline)
    a,b=fixture()
    calls={}
    for name,mod in (("baseline",base),("candidate",candidate)):
        with patch.object(mod,"cases",wraps=mod.cases) as cases, \
             patch.object(mod,"fingerprint",wraps=mod.fingerprint) as fingerprint:
            mod.compare(a,b,expected_suite_sha256=TEST_PIN)
            calls[name]={"cases":cases.call_count,"fingerprint":fingerprint.call_count}
    assert calls=={"baseline":{"cases":2,"fingerprint":2},
                   "candidate":{"cases":1,"fingerprint":1}}
    values=[[],[]]
    with tempfile.TemporaryDirectory() as d:
        paths=[Path(d)/"a.json",Path(d)/"b.json"]
        for path,report in zip(paths,(a,b)):
            path.write_text(json.dumps(report),encoding="utf-8")
        expected=measure(base,paths)[1]
        assert measure(candidate,paths)[1]==expected
        for pair in range(args.pairs):
            count={}
            for i in ((0,1) if pair%2==0 else (1,0)):
                t,result=measure((base,candidate)[i],paths)
                assert result==expected
                count[i]=t
            for i in (0,1):values[i].append(count[i])
    print(json.dumps({"pairs":args.pairs,"identical_outputs":2*args.pairs,
                      "calls":calls,"baseline":summarize(values[0]),
                      "candidate":summarize(values[1]),
                      "paired_delta":summarize([b-a for a,b in zip(*values)]),
                      "scope":"read, strict decode, comparison in-process; no inference"},
                     sort_keys=True))
if __name__=="__main__":
    main()
