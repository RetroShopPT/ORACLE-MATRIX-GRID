"""Reproduce stale immutable adoption with synthetic data; no real records."""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

from bench_bundle import HOUR, fixture, initialize, paths, snapshot, complete, timing
from publish_once import encode

EXPECTED_BASE_SHA256 = "a6aa9ceca302662e24b99f1eae70ffaeeec09138f6a4eea126d1d819c1330eec"


def module_at(path):
    spec = importlib.util.spec_from_file_location("replay_under_test", path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def prepared(root, plan, finished=False):
    initialize(root)
    anchor = root / "hourly-publication-plans" / (HOUR+".plan.json")
    targets = paths(root, plan)
    anchor.write_bytes(encode(plan))
    for k, p in zip(("feedback", "audit", "hour_record"), targets if finished else targets[:1]):
        p.write_bytes(encode(plan[k]))
    return anchor, targets


def attempt(module, root):
    try:
        result = module.resume_bundle(root, HOUR)
    except (module.Conflict, ValueError, OSError) as exc:
        return {"accepted": False, "error_type": type(exc).__name__}
    return {"accepted": True, "error_type": None,
            "reported_hour": result["hour"]}


def replacement_case(module):
    # A real same-size path replacement after the existing feedback was
    # opened for adoption, not a crafted report from outside the fixture.
    # Windows may prohibit replacing an open file; qualify this witness on POSIX.
    if os.name != "posix":
        return {"skipped": "open-file replacement witness requires POSIX"}
    plan = fixture()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        anchor, targets = prepared(root, plan)
        target = targets[0]
        replacement = root / "replacement"
        original = target.read_bytes()
        changed = original.replace(b"x", b"y")
        assert original != changed and len(original) == len(changed)
        replacement.write_bytes(changed)
        reads = 0
        swaps = 0
        io_open, os_open = io.open, os.open

        def inject(path):
            nonlocal reads, swaps
            if isinstance(path, (str, Path)) and Path(path) == target:
                reads += 1
                # Preflight reads once; final adoption reads again.
                if reads == 2:
                    os.replace(replacement, target)
                    swaps += 1

        def wrapped_io(path, *args, **kwargs):
            stream = io_open(path, *args, **kwargs)
            inject(path)
            return stream

        def wrapped_os(path, *args, **kwargs):
            fd = os_open(path, *args, **kwargs)
            inject(path)
            return fd

        with patch("io.open", wrapped_io), patch("os.open", wrapped_os):
            result = attempt(module, root)
        assert swaps == 1 and target.read_bytes() == changed
        result.update(swap_count=swaps, conflicting_feedback_preserved=True,
                      later_artifacts_created=sum(p.exists() for p in targets[1:]),
                      anchor_unchanged=anchor.read_bytes() == encode(plan))
        result["safe"] = not result["accepted"] and result["later_artifacts_created"] == 0
        return result


def flagged_case(module, name):
    """Simulate Windows reparse attribute on an otherwise regular stat."""
    plan = fixture()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        anchor, targets = prepared(root, plan, finished=True)
        flagged = dict(root=root, plans=anchor.parent, hours=targets[2].parent,
                       plan=anchor, feedback=targets[0], audit=targets[1],
                       hour=targets[2])[name]
        original_lstat = Path.lstat
        calls = 0

        def flagged_lstat(path, *args, **kwargs):
            nonlocal calls
            st = original_lstat(path, *args, **kwargs)
            if path != flagged:
                return st
            calls += 1
            return SimpleNamespace(**{key: getattr(st, key) for key in
                ("st_mode", "st_dev", "st_ino", "st_size", "st_mtime_ns",
                 "st_ctime_ns", "st_nlink")}, st_file_attributes=0x400)

        before = snapshot(root, plan)
        with patch.object(Path, "lstat", flagged_lstat):
            result = attempt(module, root)
        assert calls > 0
        result["stat_flags_simulated"] = True
        result["bytes_and_mtime_unchanged"] = before == snapshot(root, plan)
        result["safe"] = not result["accepted"] and result["bytes_and_mtime_unchanged"]
        return result


def checks(module):
    return {"replacement_during_adoption": replacement_case(module),
            **{f"reparse_{n}": flagged_case(module, n)
               for n in ("root", "plans", "hours", "plan", "feedback", "audit", "hour")}}


def measure(arms, rounds):
    result = {}
    plan = fixture()
    for finished in (False, True):
        scenario = "complete_replay" if finished else "partial_resume"
        samples = {name: [] for name in arms}
        exact = {name: 0 for name in arms}
        unchanged = {name: 0 for name in arms}
        for i in range(rounds):
            order = list(arms) if i % 2 == 0 else list(reversed(arms))
            for name in order:
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    anchor, _ = prepared(root, plan, finished)
                    before = snapshot(root, plan)
                    start = time.perf_counter_ns()
                    receipt = arms[name].resume_bundle(root, HOUR)
                    samples[name].append((time.perf_counter_ns()-start)/1e6)
                    assert receipt["plan_sha256"] == arms[name].digest(plan)
                    exact[name] += complete(root, plan)
                    after = snapshot(root, plan)
                    unchanged[name] += all(after.get(k) == v for k,v in before.items())
                    assert anchor.read_bytes() == encode(plan)
        result[scenario] = {n: {**timing(v), "exact": exact[n],
                                "unchanged": unchanged[n]} for n,v in samples.items()}
    return result


def run(baseline, candidate, rounds):
    if not 1 <= rounds <= 101:
        raise ValueError("rounds outside bound")
    actual_sha = hashlib.sha256(baseline.read_bytes()).hexdigest()
    if actual_sha != EXPECTED_BASE_SHA256:
        raise ValueError("baseline source digest mismatch")
    arms = {"baseline": module_at(baseline)}
    if candidate is not None:
        arms["candidate"] = module_at(candidate)
    cases = {n: checks(m) for n,m in arms.items()}
    result = {"baseline_sha256": actual_sha, "environment": {
         "arch": platform.machine(), "system": platform.system(), "python": platform.python_version(),
         "grid_node": False}, "checks": cases, "rounds": rounds,
         "performance": measure(arms, rounds)}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--baseline", type=Path, required=True)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--rounds", default=31, type=int)
    args = p.parse_args()
    print(json.dumps(run(args.baseline, args.candidate, args.rounds), sort_keys=True))
