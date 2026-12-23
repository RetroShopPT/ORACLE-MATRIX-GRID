"""Paired, synthetic cancellation witness over the actual scheduler path."""
import importlib
import json
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def percentile(values, p):
    return sorted(values)[math.ceil(len(values)*p)-1]


def run(variant, cancel):
    origin = ROOT / variant
    sys.path.insert(0, str(origin))
    names = ("scheduler", "orchestrator", "monitor", "test_scheduler_claim")
    try:
        witness = importlib.import_module("test_scheduler_claim")
        start = time.perf_counter_ns()
        item = witness.exercise(cancel)
        elapsed = (time.perf_counter_ns() - start) / 1e6
        return elapsed, item
    finally:
        sys.path.remove(str(origin))
        for name in names:
            sys.modules.pop(name, None)


def measure(pairs=30):
    results = {}
    for cancel in (True, False):
        group = {v: {"times": [], "launches": 0, "markers": 0, "logs": 0,
                     "statuses": {}, "row_states": {}} for v in ("baseline", "candidate")}
        for i in range(pairs):
            order = ("baseline", "candidate") if i % 2 == 0 else ("candidate", "baseline")
            for variant in order:
                ms, e = run(variant, cancel)
                g = group[variant]
                g["times"].append(ms)
                g["launches"] += e["launched"]
                g["markers"] += e["marker"]
                g["logs"] += e["log"]
                for key, value in (("statuses", e["result"]["status"]), ("row_states", e["row"]["status"])):
                    g[key][value] = g[key].get(value, 0) + 1
        for g in group.values():
            values = g.pop("times")
            g.update(p50_ms=round(statistics.median(values), 3), p95_ms=round(percentile(values, .95), 3))
        results["cancelled_before_claim" if cancel else "normal"] = group
    return {"pairs_per_scenario": pairs, "results": results}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
