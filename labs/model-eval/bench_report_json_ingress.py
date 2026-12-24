"""Measure only the synthetic command-line report comparison, not inference."""
import argparse
import json
import math
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from test_comparison_contract import fixture, TEST_PIN


def run(script, a, b):
    start=time.perf_counter_ns()
    result=subprocess.run([sys.executable, "-B", str(script), str(a), str(b),
                           "--expected-suite-sha256", TEST_PIN],
                          capture_output=True, check=True, timeout=10)
    return (time.perf_counter_ns()-start)/1e6, json.loads(result.stdout)


def summarize(values):
    return {"p50_ms":round(statistics.median(values),3),
            "p95_ms":round(sorted(values)[math.ceil(.95*len(values))-1],3)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",required=True,type=Path)
    parser.add_argument("--pairs",type=int,default=20,choices=range(5,101))
    args=parser.parse_args()
    scripts=(args.baseline.resolve(),Path(__file__).with_name("compare_reports.py").resolve())
    times=[[],[]]
    with tempfile.TemporaryDirectory() as d:
        a,b=Path(d)/"a.json",Path(d)/"b.json"
        for path,report in zip((a,b),fixture()):
            path.write_text(json.dumps(report),encoding="utf-8")
        expected=run(scripts[0],a,b)[1]
        assert run(scripts[1],a,b)[1]==expected
        for pair in range(args.pairs):
            for i in ((0,1) if pair%2==0 else (1,0)):
                elapsed,actual=run(scripts[i],a,b)
                assert actual==expected
                times[i].append(elapsed)
    print(json.dumps({"pairs":args.pairs,"identical_outputs":2*args.pairs,
                      "baseline":summarize(times[0]),"candidate":summarize(times[1])},
                     sort_keys=True))


if __name__=="__main__":
    main()
