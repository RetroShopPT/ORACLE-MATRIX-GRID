"""Same pinned synthetic lineage fixtures on prior and candidate preflights."""
import argparse
import importlib.util
import json
import math
import statistics
import tempfile
import time
from pathlib import Path
from root_preflight import identify
from test_root_training_types import CASES, SCOPE, make_types

def load_baseline(path):
    spec = importlib.util.spec_from_file_location("baseline_root_preflight", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.identify

def summarize(values):
    return {"p50_us": round(statistics.median(values) / 1000, 3),
            "p95_us": round(sorted(values)[math.ceil(len(values) * .95)-1] / 1000, 3)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=30, choices=range(5, 101))
    args = parser.parse_args()
    funcs = (load_baseline(args.baseline), identify)
    times = {key: [[], []] for key in ("valid", "invalid")}
    rows = []
    for side, field, value, expected in CASES:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            run, pin = make_types(root, side, field, value)
            comparison = []
            for pair in range(args.repeats):
                got = {}
                for i in ((0, 1) if pair % 2 == 0 else (1, 0)):
                    start = time.perf_counter_ns()
                    report = funcs[i](root, run, pin, SCOPE)
                    elapsed = time.perf_counter_ns() - start
                    got[i] = report
                    times["valid" if expected else "invalid"][i].append(elapsed)
                item = [got[i]["status"] == "verified_artifact_lineage" for i in (0, 1)]
                if expected:
                    assert got[0] == got[1]
                assert item[1] == expected
                assert not any(got[i][f] for i in (0, 1) for f in ("training", "promoted", "independence_verified"))
                comparison.append(item)
            assert all(item == comparison[0] for item in comparison)
            rows.append({"expected": expected, "baseline": comparison[0][0], "candidate": comparison[0][1]})
    print(json.dumps({"cases": len(rows), "valid": sum(r["expected"] for r in rows),
                      "pairs": len(rows) * args.repeats,
                      "baseline_correct": sum(r["expected"] == r["baseline"] for r in rows),
                      "candidate_correct": sum(r["expected"] == r["candidate"] for r in rows),
                      "baseline_false_accepts": sum(not r["expected"] and r["baseline"] for r in rows),
                      "candidate_false_accepts": sum(not r["expected"] and r["candidate"] for r in rows),
                      "timing": {key: {name: summarize(group[i]) for i, name in enumerate(("baseline", "candidate"))}
                                 for key, group in times.items()},
                      "scope": "synthetic local file hash and pinned ancestry only"}, sort_keys=True))
if __name__ == "__main__":
    main()
