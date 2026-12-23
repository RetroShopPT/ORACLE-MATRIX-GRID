"""Paired public fixtures on the two exact check/repair implementations."""
import importlib
import json
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run(variant):
    sys.path.insert(0, str(ROOT / variant))
    try:
        witness = importlib.import_module("test_practice_admission")
        counts = {}
        timings = {}
        cases = {k: list(witness.INVALID) if k == "invalid" else ["healthy"] if k == "healthy" else ["bad_label", "numeric_label"] for k in ("invalid", "healthy", "repair")}
        for group, names in cases.items():
            c = dict(total=0, checked=0, review=0, exceptions=0, repaired=0, blocked=0,
                     unchanged=0, backups=0, value_equal_rows_after_rewrite=0, safe_invalid=0)
            ms = []
            for domain in witness.DOMAINS:
                for name in names:
                    t = time.perf_counter_ns()
                    out = witness.exercise(domain, name)
                    ms.append((time.perf_counter_ns() - t) / 1e6)
                    c["total"] += 1
                    for k in ("checked", "review"):
                        c[k] += out["check"] == k
                    c["exceptions"] += out["check"].startswith("exception:")
                    for k in ("repaired", "blocked"):
                        c[k] += out["repair"] == k
                    c["unchanged"] += out["unchanged"]
                    c["backups"] += out["backup_count"]
                    c["value_equal_rows_after_rewrite"] += out["repair"] == "repaired" and out["backup_exact"] and out["repaired_rows"]
                    c["safe_invalid"] += group == "invalid" and out["check"] == "review" and out["repair"] == "blocked" and out["unchanged"] and out["backup_count"] == 0
            counts[group] = c
            timings[group] = ms
        return counts, timings
    finally:
        sys.path.pop(0)
        for name in ("test_practice_admission", "evolution", "remediation"):
            sys.modules.pop(name, None)


def measure(pairs=30):
    all_counts = {}
    all_timings = {}
    for i in range(pairs):
        for v in ("baseline", "candidate") if i % 2 == 0 else ("candidate", "baseline"):
            c, t = run(v)
            if v in all_counts:
                assert c == all_counts[v], "non-reproducible outcomes"
                for k, values in t.items():
                    all_timings[v][k].extend(values)
            else:
                all_counts[v] = c
                all_timings[v] = t
    summary = {}
    for v, groups in all_timings.items():
        summary[v] = {}
        for k, values in groups.items():
            summary[v][k] = dict(all_counts[v][k], timing_samples=len(values),
                p50_ms=round(statistics.median(values), 4),
                p95_ms=round(sorted(values)[math.ceil(len(values)*.95)-1], 4))
    return dict(pairs=pairs, results=summary)


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
