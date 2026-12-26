"""Synthetic fixture and measurement; no access to real model reports."""
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import tempfile
import time

from hourly_reference import reference

START = dt.datetime(2000, 1, 1, 10, tzinfo=dt.timezone.utc)
END = START + dt.timedelta(hours=1)


def report(timestamp, n=0):
    return {"observed_at": timestamp, "domain": ["m68k", "arm64", "python"][n % 3],
            "evaluation_scope": "synthetic", "train_presentations": 80,
            "optimizer_updates": 40, "accepted_experimental": False,
            "adapter_saved": False, "promoted": False,
            "batch_split_sha256": {"train": hashlib.sha256(f"synthetic-{n}".encode()).hexdigest()},
            "scores": {s: {"total": 10, "baseline": 3, "candidate": 4,
                            "regressions": 0} for s in ("validation", "test")}}


def create_fixture(root: Path, late: bool):
    expected = {}
    for n in range(512):
        name = f"synthetic-{n:04d}"
        folder = root / name
        folder.mkdir()
        if n < 48:
            # 16 intact mtimes, 16 late, 16 misleading old mtimes.
            timestamp = START + dt.timedelta(seconds=n * 73)
            if n % 2:
                timestamp = timestamp.astimezone(dt.timezone(dt.timedelta(hours=5, minutes=30)))
            mtime = START + (dt.timedelta(hours=9) if late and 16 <= n < 32 else
                             dt.timedelta(hours=-8) if late and 32 <= n < 48 else
                             dt.timedelta(minutes=17))
        else:
            timestamp = END + dt.timedelta(seconds=n-48) if n % 2 == 0 else START - dt.timedelta(seconds=n)
            mtime = START + dt.timedelta(minutes=30) if n < 148 else timestamp
        payload = json.dumps(report(timestamp.isoformat(), n), sort_keys=True).encode()
        f = folder / "report.json"
        f.write_bytes(payload)
        os.utime(f, (mtime.timestamp(), mtime.timestamp()))
        if n < 48:
            expected[name] = hashlib.sha256(payload).hexdigest()
    for n in range(4):
        (root / f"unfinished-{n}").mkdir()
    (root / "unrelated.txt").write_text("synthetic")
    return expected


def accuracy(result, expected):
    got = {r["run"]: r["report_sha256"] for r in result["reports"]}
    return {"expected": len(expected), "matched": sum(got.get(k) == v for k, v in expected.items()),
            "unexpected": len(got.keys()-expected.keys()), "wrong_digest": sum(
                k in expected and digest != expected[k] for k, digest in got.items()),
            "windows": result["windows"], "errors": result["errors"]}


def measure():
    from hourly_membership import scan_hour
    out = {"environment": {"arch": platform.machine(), "system": platform.system(),
                           "python": platform.python_version(), "grid_node": False},
           "scope": "synthetic CPU filesystem selection+aggregation, warm file cache",
           "rounds": 21, "reports_per_fixture": 512, "unfinished_per_fixture": 4, "scenarios": {}}
    for label, late in (("normal", False), ("restored_mtimes", True)):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = create_fixture(root, late)
            manifest = hashlib.sha256(json.dumps(expected, sort_keys=True).encode()).hexdigest()
            assert out.setdefault("expected_membership_and_payload_hashes_sha256", manifest) == manifest
            arms = (("reference", reference), ("candidate", scan_hour))
            timings = {name: [] for name, _ in arms}
            results = {}
            for i in range(out["rounds"]):
                for name, fn in (arms if i % 2 == 0 else arms[::-1]):
                    t = time.perf_counter_ns()
                    result = fn(root, START, END)
                    timings[name].append((time.perf_counter_ns()-t)/1e6)
                    sample = accuracy(result, expected)
                    if name == "candidate":
                        sample.update(scanned_reports=result["scanned_reports"],
                                      scanned_bytes=result["scanned_bytes"], unfinished=result["unfinished"])
                    if name in results:
                        assert results[name] == sample
                    results[name] = sample
                    assert sample["wrong_digest"] == 0 and sample["unexpected"] == 0
                    assert sample["matched"] == (16 if late and name == "reference" else 48)
                    if name == "candidate":
                        assert result["unfinished"] == 4 and result["scanned_reports"] == 512
                        assert result["domains"] == {"m68k": 16, "arm64": 16, "python": 16}
                        assert result["scores"] == {f"{split}_{k}": value
                            for split in ("validation", "test") for k, value in
                            (("total", 480), ("baseline", 144), ("candidate", 192), ("regressions", 0))}
                        assert result["windows"] == {"reports": 48, "presentations": 3840,
                            "optimizer_updates": 1920, "accepted": 0, "saved": 0, "promoted": 0}
            for name in results:
                t = timings[name]
                results[name]["p50_ms"] = round(statistics.median(t), 3)
                results[name]["p95_ms"] = round(sorted(t)[math.ceil(.95*len(t))-1], 3)
            out["scenarios"][label] = results
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--baseline"]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = create_fixture(root, True)
            t = time.perf_counter_ns()
            stat = accuracy(reference(root, START, END), expected)
            stat["time_ms"] = (time.perf_counter_ns()-t)/1e6
            print(json.dumps(stat, indent=2))
    else:
        print(json.dumps(measure(), indent=2, sort_keys=True))
