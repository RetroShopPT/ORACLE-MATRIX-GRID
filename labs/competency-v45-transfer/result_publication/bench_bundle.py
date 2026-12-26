"""One hypothesis, reproducible synthetic crash/replay benchmark."""
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

import hourly_bundle as bundle
from publish_once import encode, publish_json_once

HOUR = "2024-01-02T03"


def fixture(variant="x"):
    feedback = {"synthetic": True, "payload": variant * 8192}
    f = "synthetic-2024-01-02T04-feedback.json"
    a = "audit-supervision-synthetic-2024-01-02T04.json"
    audit = {"synthetic": True, "observed_at": "2024-01-02T04:05:00+00:00",
             "oracle_feedback": {"file": f, "sha256": bundle.digest(feedback)},
             "payload": variant * 16384}
    hour = {"period_start_utc": "2024-01-02T03:00:00+00:00",
            "period_end_utc": "2024-01-02T04:00:00+00:00",
            "source_audit": a, "source_audit_sha256": bundle.digest(audit),
            "payload": variant * 32768}
    return {"schema": 1, "hour": HOUR, "feedback_name": f, "audit_name": a,
            "feedback": feedback, "audit": audit, "hour_record": hour}


def paths(root, plan):
    return [root / plan["feedback_name"], root / plan["audit_name"],
            root / "hourly-comparison" / (HOUR + ".json")]


def initialize(root):
    for name in ("hourly-comparison", "hourly-publication-plans"):
        (root / name).mkdir()


def baseline(root, plan, stop=0):
    """Same preflight + sequential exclusive publication as the hourly driver.

    Only synthetic closed-hour data; linking hashes precomputed rather than
    constructed between writes (identical canonical final bytes).
    """
    targets = paths(root, plan)
    for target in targets:
        assert not target.exists(), "already exists"
    for i, (path, key) in enumerate(zip(targets, ("feedback", "audit", "hour_record")), 1):
        receipt = publish_json_once(path, plan[key], max_bytes=bundle.ARTIFACT_LIMIT)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == receipt["sha256"]
        assert json.loads(path.read_bytes()) == plan[key]
        if i == stop:
            os._exit(73)


def worker(root, mode, stop, variant):
    plan = fixture(variant)
    if mode == "baseline":
        baseline(root, plan, stop)
        return
    original = bundle._publish_or_adopt
    count = 0

    def interrupt(path, obj, limit):
        nonlocal count
        status = original(path, obj, limit)
        count += 1
        if count == stop + 1 and stop >= 0:
            os._exit(73)
        return status

    if mode == "candidate":
        bundle._publish_or_adopt = interrupt
        bundle.publish_bundle(root, plan)
    elif mode in ("candidate-link", "candidate-before-plan-link"):
        original_link = os.link
        linked = 0

        def interrupted_link(src, dst):
            nonlocal linked
            if mode == "candidate-before-plan-link" and linked == 0:
                os._exit(73)
            original_link(src, dst)
            linked += 1
            if linked == stop + 1:
                os._exit(73)

        os.link = interrupted_link
        bundle.publish_bundle(root, plan)
    elif mode == "resume":
        bundle.resume_bundle(root, HOUR)
    else:
        raise ValueError("invalid mode")


def child(root, mode, stop=-1, variant="x"):
    return subprocess.run([sys.executable, __file__, "--child", str(root),
                           mode, str(stop), variant], capture_output=True, timeout=30)


def snapshot(root, plan):
    return {p.name: (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mtime_ns)
            for p in paths(root, plan) if p.exists()}


def complete(root, plan):
    return all(p.is_file() and p.read_bytes() == encode(plan[k])
               for p, k in zip(paths(root, plan), ("feedback", "audit", "hour_record")))


def timing(samples):
    ordered = sorted(samples)
    return {"count": len(samples), "p50_ms": round(statistics.median(ordered), 3),
            "p95_ms": round(ordered[(95 * len(ordered) + 99) // 100 - 1], 3)}


def measure(repetitions=8, clean_repetitions=24):
    plan = fixture()
    modes = ("baseline", "candidate")
    counts = {m: {"safe": 0, "unchanged": 0, "exact": 0, "cold": [], "retry": []}
              for m in modes}
    for crash_after in (1, 2, 3):
        for i in range(repetitions):
            for mode in (modes if i % 2 == 0 else modes[::-1]):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    initialize(root)
                    assert child(root, mode, crash_after).returncode == 73
                    before = snapshot(root, plan)
                    assert len(before) == crash_after
                    t = time.perf_counter_ns()
                    retry = child(root, "resume" if mode == "candidate" else "baseline")
                    counts[mode]["retry"].append((time.perf_counter_ns() - t) / 1e6)
                    counts[mode]["safe"] += retry.returncode == 0 and complete(root, plan)
                    after = snapshot(root, plan)
                    counts[mode]["unchanged"] += all(after.get(k) == v for k, v in before.items())
    for i in range(clean_repetitions):
        for mode in (modes if i % 2 == 0 else modes[::-1]):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                initialize(root)
                t = time.perf_counter_ns()
                status = child(root, mode)
                counts[mode]["cold"].append((time.perf_counter_ns() - t) / 1e6)
                counts[mode]["exact"] += status.returncode == 0 and complete(root, plan)
    results = {mode: {"interruption_cases": repetitions * 3,
                      "safe_completed_retries": c["safe"],
                      "existing_artifacts_preserved": c["unchanged"],
                      "cold_exact": c["exact"], "cold_latency": timing(c["cold"]),
                      "retry_latency": timing(c["retry"])}
               for mode, c in counts.items()}
    # Extra anchor-only interruption has no baseline analogue.
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        initialize(root)
        assert child(root, "candidate", 0).returncode == 73
        assert snapshot(root, plan) == {}
        assert child(root, "resume").returncode == 0 and complete(root, plan)
    return {"synthetic_only": True, "python": sys.version.split()[0],
            "artifact_bytes": [len(encode(plan[k])) for k in ("feedback", "audit", "hour_record")],
            "plan_bytes": len(encode(plan)), "plan_only_interruption_recovered": True,
            "comparison": results, "scope": "local process exit; not host restart or power loss"}


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        worker(Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5])
    else:
        print(json.dumps(measure(), indent=2, sort_keys=True))
