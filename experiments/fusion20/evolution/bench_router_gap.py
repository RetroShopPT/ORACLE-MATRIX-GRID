"""Synthetic paired replay, including independent negative controls."""
from itertools import product
from statistics import median
from time import perf_counter_ns
from datetime import datetime, timezone
import json

from inference_gap import diagnose


def make_case(flags):
    same, absent, refused, deferred, repeated, isolated, held, contiguous = flags
    anchor = dict(slot=100, record_slot=100, observed_at=30001, interval_seconds=300,
                  training=False, promoted=False, audit_present=False,
                  status="deferred", reason="lock_unavailable")
    window = dict(start=100, end=107, records=[anchor] + [
        dict(slot=n, missing=True) for n in range(101, 107)])
    first = dict(at=32101, observed_at=datetime.fromtimestamp(32090, timezone.utc).isoformat(),
                 marker_started=30100, marker_sha="a"*64, stable=True, pid=456,
                 owner_present=False, probe="ConnectionRefusedError", last_slot=100,
                 last_cycle=30001, worker="resource_deferred", reason="inference")
    second = dict(first, at=32180, observed_at=datetime.fromtimestamp(32160, timezone.utc).isoformat(),
                  marker_sha=("a" if same else "b") * 64, owner_present=not absent,
                  probe="ConnectionRefusedError" if refused else "TimeoutError",
                  reason="inference" if deferred else "resources")
    rows = [dict(id=i, at=t, router="ready" if i == 1 else "unavailable",
                 fusion="ready", quarantine=True, reservation="recovery_required")
            for i, t in enumerate([31100, 31400, 31700, 32000], 1)]
    if not repeated:
        rows = rows[:2]
        for row in rows:
            row["at"] += 600
    if not isolated:
        rows[-1]["fusion"] = "unavailable"
    if not held:
        rows[-1]["quarantine"] = False
    if not contiguous:
        rows[-1]["id"] += 1
    return (window, first, second), rows


def replay(check, args, rows):
    options = dict(budget_seconds=280, worker_max_age=120)
    if check is None:
        return diagnose(*args, **options)
    return check(*args, watchdog=rows, **options)


def score(check=None):
    hits = false = misses = correct = 0
    for flags in product((False, True), repeat=8):
        args, rows = make_case(flags)
        report = replay(check, args, rows)
        observed = report.get("router_gap") == "owner_absent_router_refused"
        expected = all(flags)
        hits += observed and expected
        false += observed and not expected
        misses += not observed and expected
        correct += not observed and not expected
    return dict(hits=hits, false_alarms=false, missed=misses, controls=correct)


def measure(check):
    args, rows = make_case([True]*8)
    times = [[], []]
    for i in range(110):
        for j in (i % 2, 1 - i % 2):
            fn = (None, check)[j]
            start = perf_counter_ns()
            for _ in range(100):
                replay(fn, args, rows)
            elapsed = (perf_counter_ns()-start) / 100
            if i >= 10:
                times[j].append(elapsed)
    return [dict(p50_ns=round(median(t)), p95_ns=round(sorted(t)[94]),
                 p99_ns=round(sorted(t)[98])) for t in times]


if __name__ == "__main__":
    from router_gap import review
    print(json.dumps(dict(baseline=score(), candidate=score(review), cost=measure(review))))
