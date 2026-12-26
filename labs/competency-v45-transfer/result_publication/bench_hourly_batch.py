"""Synthetic closed-hour recovery benchmark. No live reports or model data."""
import argparse
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import tempfile
import time
import types

from bench_hourly_membership import START, report

# Exact PR #51 implementation; verified before executing any supplied file.
REFERENCE_SHA256 = "111b60201d3165f2c56f2e9328ccf26ee339135b66b54eae60619f0f63e9dd4b"
ONE_HOUR = dt.timedelta(hours=1)
HOURS = tuple(START + i*ONE_HOUR for i in range(6))
REPORTS = 1024


def load_reference(path):
    source = Path(path).read_bytes()
    if hashlib.sha256(source).hexdigest() != REFERENCE_SHA256:
        raise ValueError("reference bytes differ from pinned PR #51")
    reference = types.ModuleType("pinned_hourly_membership")
    exec(compile(source, "pinned_hourly_membership.py", "exec"), reference.__dict__)
    return reference.scan_hour


def fixture(root):
    expected = {hour: {} for hour in HOURS}
    for i in range(REPORTS):
        # 64 independently assigned records per selected hour; all other
        # records lie outside the requested six consecutive hours.
        bucket, offset = divmod(i, 64)
        if bucket < len(HOURS):
            hour = HOURS[bucket]
            instant = hour + dt.timedelta(seconds=offset*55)
        else:
            hour = None
            instant = START + dt.timedelta(hours=10+bucket, seconds=offset*55)
        stamp = instant.astimezone(dt.timezone(dt.timedelta(hours=-4))).isoformat() if i%3==0 else (
            instant.timestamp() if i%3==1 else instant.isoformat())
        payload = json.dumps(report(stamp, i), sort_keys=True).encode()
        name = f"synthetic-{i:04d}"
        folder = root/name
        folder.mkdir()
        path = folder/"report.json"
        path.write_bytes(payload)
        # Restored mtimes, deliberately unrelated to membership.
        mtime = instant + dt.timedelta(days=3 if i%2 else -3)
        os.utime(path, (mtime.timestamp(), mtime.timestamp()))
        if hour is not None:
            expected[hour][name] = hashlib.sha256(payload).hexdigest()
    for i in range(5):
        (root/f"unfinished-{i}").mkdir()
    (root/"notes.txt").write_text("synthetic")
    return expected


def validate(actual, expected, requested):
    assert set(actual) == set(requested)
    for hour in requested:
        result = actual[hour]
        records = {r["run"]: r["report_sha256"] for r in result["reports"]}
        assert records == expected[hour]
        assert result["windows"] == {
            "reports": 64, "presentations": 5120, "optimizer_updates": 2560,
            "accepted": 0, "saved": 0, "promoted": 0,
        }
        assert result["scanned_reports"] == REPORTS
        assert result["unfinished"] == 5 and result["scan_completed"]
        assert result["entries"] == REPORTS+6 and result["errors"] == 0


def quantiles(samples):
    return {"p50_ms": round(statistics.median(samples), 3),
            "p95_ms": round(sorted(samples)[math.ceil(.95*len(samples))-1], 3)}


def measure(path, rounds, baseline_only):
    reference = load_reference(path)
    if not baseline_only:
        from hourly_batch_membership import scan_hours
    out = {"reference_sha256": REFERENCE_SHA256, "rounds": rounds,
           "synthetic_reports": REPORTS, "environment": {
               "system": platform.system(), "arch": platform.machine(),
               "python": platform.python_version(), "grid_node": False},
           "scenarios": {}}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        expected = fixture(root)
        out["fixture_manifest_sha256"] = hashlib.sha256(json.dumps(
            {k.isoformat(): v for k,v in expected.items()}, sort_keys=True).encode()).hexdigest()
        for name, requested in (("single_hour", HOURS[:1]), ("six_hours", HOURS)):
            def old():
                return {h: reference(root, h, h + ONE_HOUR) for h in requested}

            def new():
                return scan_hours(root, requested)

            arms = [("reference", old)] if baseline_only else [("reference", old), ("candidate", new)]
            metrics = {k: [] for k,_ in arms}
            exact = None
            for i in range(rounds):
                for key, fn in (arms if i%2==0 else arms[::-1]):
                    begin = time.perf_counter_ns()
                    results = fn()
                    metrics[key].append((time.perf_counter_ns()-begin)/1e6)
                    validate(results, expected, requested)
                    if exact is None:
                        exact = results
                    assert results == exact, "entire result differs from pinned reference"
            sample = next(iter(exact.values()))
            out["scenarios"][name] = {
                "hours": len(requested), "exact_membership": len(requested)*64,
                "reference": dict(quantiles(metrics["reference"]),
                                  scans=len(requested),
                                  reports_read=sample["scanned_reports"]*len(requested),
                                  payload_bytes_read=sample["scanned_bytes"]*len(requested)),
            }
            if not baseline_only:
                out["scenarios"][name]["candidate"] = dict(quantiles(metrics["candidate"]),
                    scans=1, reports_read=sample["scanned_reports"],
                    payload_bytes_read=sample["scanned_bytes"])
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True)
    p.add_argument("--rounds", type=int, default=17)
    p.add_argument("--baseline-only", action="store_true")
    args = p.parse_args()
    if not __debug__ or not 1 <= args.rounds <= 25:
        p.error("assertions and bounded rounds required")
    print(json.dumps(measure(args.reference, args.rounds, args.baseline_only), indent=2, sort_keys=True))
