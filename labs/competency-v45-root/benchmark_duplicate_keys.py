"""Measure identical paired preflight paths with pinned synthetic reports."""
import argparse
import importlib.util
import json
import math
import statistics
import tempfile
import time
from pathlib import Path

from root_preflight import identify
from test_root_duplicate_keys import CASES, SCOPE, make_case

def summary(xs):
    return {"p50_us": round(statistics.median(xs) / 1000, 3),
            "p95_us": round(sorted(xs)[math.ceil(len(xs) * .95)-1] / 1000, 3)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=30, choices=range(5, 101))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("prior_root", args.baseline)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    funcs = (old.identify, identify)
    times = {key: [[], []] for key in ("valid", "invalid")}
    rows = []
    for case in CASES:
        expected = case[-1]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            run, pin = make_case(root, case)
            outcomes = []
            for n in range(args.repeats):
                got = {}
                for i in ((0, 1) if n % 2 == 0 else (1, 0)):
                    start = time.perf_counter_ns()
                    got[i] = funcs[i](root, run, pin, SCOPE)
                    times["valid" if expected else "invalid"][i].append(time.perf_counter_ns()-start)
                outcome = [got[i]["status"] == "verified_artifact_lineage" for i in (0, 1)]
                if expected:
                    assert got[0] == got[1]
                else:
                    assert got[1]["reason"] == "duplicate_json_member"
                assert all(got[i][flag] is False for i in (0,1)
                           for flag in ("training","promoted","independence_verified","model_evaluation"))
                assert outcome[1] == expected
                outcomes.append(outcome)
            assert all(item == outcomes[0] for item in outcomes)
            rows.append((expected, *outcomes[0]))
    print(json.dumps({"cases": len(rows), "valid": sum(r[0] for r in rows),
                      "pairs": len(rows)*args.repeats,
                      "baseline_correct": sum(r[0]==r[1] for r in rows),
                      "candidate_correct": sum(r[0]==r[2] for r in rows),
                      "baseline_false_accepts": sum(not r[0] and r[1] for r in rows),
                      "candidate_false_accepts": sum(not r[0] and r[2] for r in rows),
                      "timing": {kind: {label: summary(groups[i]) for i,label in enumerate(("baseline","candidate"))}
                                 for kind,groups in times.items()},
                      "scope":"synthetic pinned report JSON; not model or data independence"}, sort_keys=True))
if __name__ == "__main__":
    main()
