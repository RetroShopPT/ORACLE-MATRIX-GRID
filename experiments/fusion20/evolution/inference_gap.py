"""Offline diagnostic for an inference marker and a silent end of a slot window.

Caller supplies bounded, closed slot metadata and two independent snapshots.
No filesystem, network, process, lock, routing or admission operations.
"""
from datetime import datetime, timezone
from math import isfinite
import re

from lease_health import INTERVAL_SECONDS, MAX_SLOTS, classify, summarize


def _seconds(value):
    if type(value) not in (int, float) or not 0 < value < 2**40 or not isfinite(value):
        raise ValueError("invalid timestamp")
    return value


def _sample(sample):
    if type(sample) is not dict:
        raise ValueError("invalid observation")
    at = _seconds(sample.get("at"))
    stamp = sample.get("observed_at")
    if type(stamp) is not str or len(stamp) > 40:
        raise ValueError("invalid worker timestamp")
    worker = datetime.fromisoformat(stamp)
    if worker.utcoffset() != timezone.utc.utcoffset(None):
        raise ValueError("UTC worker timestamp required")
    when = _seconds(worker.timestamp())
    if when > at:
        raise ValueError("future worker observation")
    if type(sample.get("stable")) is not bool:
        raise ValueError("invalid stability")
    marker = sample.get("marker_sha")
    started = sample.get("marker_started")
    if marker is not None or started is not None:
        if type(marker) is not str or not re.fullmatch("[a-f0-9]{64}", marker):
            raise ValueError("invalid marker fingerprint")
        if _seconds(started) > at:
            raise ValueError("future marker")
    return at, when, (marker, started)


def _history_boundary(history, window):
    """Require a single observed anchor followed by explicit absences up to end."""
    prefix = summarize(**history)
    start = prefix["start"]
    if prefix["end"] != window["start"] or window["end"] - start > MAX_SLOTS:
        raise ValueError("non-adjacent or oversized inference history")
    anchor = None
    for part in (history, window):
        # summarize already validated slot types, bounds and uniqueness.
        if len(part["records"]) != part["end"] - part["start"]:
            return None
        for row in part["records"]:
            if row["slot"] == start:
                anchor = row
            elif set(row) != {"slot", "missing"} or row["missing"] is not True:
                return None
    return anchor


def diagnose(window, before, after, *, budget_seconds, worker_max_age, history=None):
    """Keep unknown slots unknown. Correlation is not proof of cause or inactivity."""
    if any(type(n) is not int or n <= 0 for n in (budget_seconds, worker_max_age)):
        raise ValueError("invalid timing bounds")
    baseline = summarize(**window)
    t0, w0, m0 = _sample(before)
    t1, w1, m1 = _sample(after)
    end = baseline["end"]
    if t1 <= t0 or int(t1) // INTERVAL_SECONDS != end:
        raise ValueError("out of order or stale window")
    by_slot = {r["slot"]: r for r in window["records"]}
    missing = 0
    for slot in range(end-1, baseline["start"]-1, -1):
        row = by_slot.get(slot)
        if row is not None and row.get("missing") is not True:
            break
        if row is not None and set(row) != {"slot", "missing"}:
            break
        missing += 1
    last = end - missing - 1
    boundary = by_slot.get(last)
    result = dict(slots=baseline, trailing_absent=missing, status="inconclusive",
                  continuous_inference_proven=False, lease_available=None,
                  dispatch_verified=False, automatic_recovery_allowed=False)
    if history is not None:
        # A previous window must never override a local observation.
        if missing != end - baseline["start"]:
            raise ValueError("history only applies to an entirely absent window")
        boundary = _history_boundary(history, window)
        if boundary is not None:
            last = boundary["slot"]
    if (missing == 0 or boundary is None or
            classify(boundary, last) in ("invalid", "unknown")):
        return result
    if not (before["stable"] and after["stable"] and m0 == m1 and m1[0]):
        return result
    started = m1[1]
    if (not boundary["observed_at"] <= started <= (last+1)*INTERVAL_SECONDS
            or t0-started <= budget_seconds or not started <= w0 <= t0 < w1
            or max(t0-w0, t1-w1) > worker_max_age):
        return result
    if not all(type(s.get("last_slot")) is int and s["last_slot"] == last
               and type(s.get("last_cycle")) is int and s["last_cycle"] == boundary["observed_at"]
               for s in (before, after)):
        return result
    if not all(s.get("worker") == "resource_deferred" and s.get("reason") == "inference"
               for s in (before, after)):
        return result
    if history is not None:
        result["absent_since_last_cycle"] = end - last - 1
    result.update(status="persistent_marker_with_inference_deferrals",
                  marker_age_seconds=int(t1-started),
                  observation_span_seconds=int(t1-t0),
                  inventory_ready_both=all(s.get("health_http") == 200 and
                      s.get("scope") == "local_capability_only" and s.get("inventory") == "ready"
                      for s in (before, after)),
                  empty_residency_both=all(type(s.get(k)) is int and s[k] == 0
                      for s in (before, after) for k in ("residents", "secondary")))
    return result
