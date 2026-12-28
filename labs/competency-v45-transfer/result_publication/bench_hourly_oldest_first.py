"""Qualify narrowing a closed-hour recovery batch, without private reports.

Only the original synthetic fixture and read-only scanner are used. "First"
means scanner return, not publication, lease success, or inference latency.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import tempfile
import time
from unittest.mock import patch

from bench_hourly_batch import fixture, HOURS, REPORTS, validate, quantiles
import hourly_batch_membership as batch
import hourly_membership as single

PINS = {
    "hourly_membership.py": "89c04a51c996a5231d34324f16539e3fdc2fccf57ee30e90e9b004d04ed5762f",
    "hourly_batch_membership.py": "9bd04f28ab7c11b9038aa7b85e5459656af7813a15fd55ff1806ecde5b6c65b7",
}
OPTIONS = dict(include_score_coverage=True, include_payload_repetition=True)


def trial(root, hours, *, oldest_first):
    """Same requested hours and scanner; count actual read calls in both paths."""
    reads = first_reads = 0
    values = {}
    first_ms = None
    original_single, original_batch = single._read_report, batch._read_report

    def counted(fn):
        def read(*args):
            nonlocal reads
            result = fn(*args)
            reads += 1
            return result
        return read

    with patch.object(single, "_read_report", counted(original_single)), \
         patch.object(batch, "_read_report", counted(original_batch)):
        begin = time.perf_counter_ns()
        groups = [(hour,) for hour in hours] if oldest_first else [hours]
        for group in groups:
            result = batch.scan_hours(root, group, **OPTIONS)
            values.update(result)
            if first_ms is None:
                first_ms = (time.perf_counter_ns() - begin)/1e6
                first_reads = reads
        total_ms = (time.perf_counter_ns() - begin)/1e6
    return values, dict(first_ms=first_ms, all_ms=total_ms,
                        first_reads=first_reads, all_reads=reads)


def measure(rounds):
    assert __debug__ and 1 <= rounds <= 25
    for name, digest in PINS.items():
        assert hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() == digest
    out = {"schema": 1, "scope": "synthetic scanner return; no publication, lease, or training",
           "source_sha256": PINS, "rounds": rounds, "synthetic_reports": REPORTS,
           "environment": {"system": platform.system(), "arch": platform.machine(),
                           "python": platform.python_version(), "grid_node": False},
           "scenarios": {}}
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        expected = fixture(root)
        out["fixture_manifest_sha256"] = hashlib.sha256(json.dumps(
            {k.isoformat(): v for k,v in expected.items()}, sort_keys=True).encode()).hexdigest()
        for count in (3, 4):
            hours = HOURS[:count]
            samples = {"batch": [], "oldest_first": []}
            reference = None
            for i in range(rounds):
                arms = (False, True) if i % 2 == 0 else (True, False)
                for narrow in arms:
                    result, sample = trial(root, hours, oldest_first=narrow)
                    validate(result, expected, hours)
                    if reference is None:
                        reference = result
                    assert result == reference
                    assert sample["first_reads"] == REPORTS
                    assert sample["all_reads"] == REPORTS * (count if narrow else 1)
                    samples["oldest_first" if narrow else "batch"].append(sample)
            out["scenarios"][str(count)] = {
                "hours": count, "all_results_exact": True,
                "validated_report_memberships": count * 64,
                **{name: {"first_return": quantiles([x["first_ms"] for x in trials]),
                          "all_returns": quantiles([x["all_ms"] for x in trials]),
                          "reads_before_first": trials[0]["first_reads"],
                          "reads_all": trials[0]["all_reads"]}
                   for name, trials in samples.items()}}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rounds", type=int, default=15)
    a = p.parse_args()
    if not __debug__ or not 1 <= a.rounds <= 25:
        p.error("assertions and bounded rounds required")
    print(json.dumps(measure(a.rounds), indent=2, sort_keys=True))
