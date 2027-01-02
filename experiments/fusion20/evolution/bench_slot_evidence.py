"""Synthetic fixture and independent repeated-scan reference for closed slots."""
import json
from statistics import median
from time import perf_counter_ns

from lease_health import summarize


def fixture(size=288):
    start = 100
    records, nats, reports, deferrals = [], [], [], []
    for i in range(size):
        slot = start + i
        if i % 5:
            records.append(dict(slot=slot, record_slot=slot, observed_at=300*slot+3,
                                interval_seconds=300, training=False, promoted=False,
                                status="deferred", reason="lock_unavailable", audit_present=False))
        if i % 7:
            row = dict(slot=slot, status="pass")
            if i % 4 == 1:
                row.update(status="failed", error="TimeoutError")
            nats.append(row)
        for k in range(i % 4):
            reports.append(dict(report_id=1+len(reports), observed_at=300*slot+k,
                                optimizer_updates=k+1))
        if i % 3:
            deferrals.append(dict(status="resource_deferred", observed_at=300*slot+299))
    return dict(start=start, end=start+size, records=records,
                nats=nats, reports=reports, deferrals=deferrals)


def scan(start, end, records, *, nats, reports, deferrals):
    """Slow comparison on known-valid, deduplicated inputs only."""
    base = summarize(start, end, records)
    counts = dict(pass_slots=0, failed_slots=0, missing_slots=0, timeout_slots=0,
                  report_slots=0, reports=0, updates=0, deferred_slots=0,
                  timeout_with_reports=0, reports_in_timeouts=0, updates_in_timeouts=0,
                  deferred_with_reports=0, reports_without_cycle=0)
    for i in range(start, end):
        here = [r for r in reports if i*300 <= r["observed_at"] < (i+1)*300]
        event = next((r for r in nats if r["slot"] == i), {})
        counts[event.get("status", "missing")+"_slots"] += 1
        counts["report_slots"] += bool(here)
        counts["reports"] += len(here)
        updates = sum(r["optimizer_updates"] for r in here)
        counts["updates"] += updates
        if event.get("error") == "TimeoutError":
            counts["timeout_slots"] += 1
            counts["timeout_with_reports"] += bool(here)
            counts["reports_in_timeouts"] += len(here)
            counts["updates_in_timeouts"] += updates
        if any(i*300 <= d["observed_at"] < (i+1)*300 for d in deferrals):
            counts["deferred_slots"] += 1
            counts["deferred_with_reports"] += bool(here)
        if not any(r["slot"] == i for r in records):
            counts["reports_without_cycle"] += len(here)
    return dict(coordinator=base, observations=counts)


def compare(doc, candidate, pairs=50):
    expected = scan(**doc)
    samples = [[], []]
    for i in range(pairs+5):
        for j in (i % 2, 1-i % 2):
            fn = (scan, candidate)[j]
            t = perf_counter_ns()
            result = fn(**doc)
            elapsed = perf_counter_ns()-t
            if result != expected:
                raise AssertionError("divergent evidence")
            if i >= 5:
                samples[j].append(elapsed)
    def summary(times):
        return dict(p50_ns=round(median(times)), p95_ns=sorted(times)[(95*pairs-1)//100])
    return dict(observations=expected["observations"], pairs=pairs,
                scan=summary(samples[0]), indexed=summary(samples[1]))


if __name__ == "__main__":
    from slot_evidence import reconcile
    print(json.dumps(compare(fixture(), reconcile)))
