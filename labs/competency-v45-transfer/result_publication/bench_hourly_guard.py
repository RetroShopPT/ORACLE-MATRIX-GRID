"""Compare cooperative guard vs caller-only guard on identical synthetic files."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import statistics
import math
import sys
import tempfile
import time
import types
from unittest.mock import patch

from bench_hourly_batch import fixture, HOURS
import hourly_membership as candidate_single
import hourly_batch_membership as candidate_batch

PINS = {
    "hourly_membership.py": "89c04a51c996a5231d34324f16539e3fdc2fccf57ee30e90e9b004d04ed5762f",
    "hourly_batch_membership.py": "9bd04f28ab7c11b9038aa7b85e5459656af7813a15fd55ff1806ecde5b6c65b7"}
def parent(path):
    modules = []
    for name, pin in PINS.items():
        raw = (path / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise ValueError("parent hash mismatch")
        modules.append(types.ModuleType(name[:-3]))
        if len(modules) == 1:
            exec(compile(raw, name, "exec"), modules[-1].__dict__)
        else:
            with patch.dict(sys.modules, {"hourly_membership": modules[0]}):
                exec(compile(raw, name, "exec"), modules[-1].__dict__)
    return modules[-1]
def q(samples):
    return {"p50_ms": round(statistics.median(samples), 3),
            "p95_ms": round(sorted(samples)[math.ceil(.95*len(samples))-1], 3)}
def trial(module, kind, root, stop_after):
    reads = 0
    read = module._read_report
    def counted(*args):
        nonlocal reads
        x = read(*args)
        reads += 1
        return x
    def guard():
        if stop_after is not None and reads >= stop_after:
            raise RuntimeError("pause")
    kwargs = dict(include_score_coverage=True, include_payload_repetition=True)
    t = time.perf_counter_ns()
    result = None
    stopped = False
    with patch.object(module, "_read_report", side_effect=counted):
        try:
            if kind == "parent":
                guard()
                value = module.scan_hours(root, HOURS[:3], **kwargs)
                guard()
            else:
                value = module.scan_hours(root, HOURS[:3], guard=guard, **kwargs)
            result = value
        except RuntimeError as e:
            assert str(e) in ("pause", "guard_stopped"), str(e)
            stopped = True
    return result, reads, stopped, (time.perf_counter_ns()-t)/1e6
def run(parent_path, rounds):
    old = parent(parent_path)
    modules = [("parent", old), ("candidate", candidate_batch)]
    result = {"environment": {"system": platform.system(), "arch": platform.machine(),
              "python": platform.python_version(), "grid_node": False},
              "parent_sha256": PINS, "rounds": rounds, "synthetic_reports": 1024,
              "requested_hours": 3, "scenarios": {}}
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        expected = fixture(root)
        for label, stop in (("normal", None), ("pause_after_3_reads", 3)):
            samples = {k: [] for k, _ in modules}
            counts = {k: [] for k, _ in modules}
            exact = None
            for i in range(rounds):
                for kind, module in (modules if i%2 == 0 else modules[::-1]):
                    v, reads, stopped, elapsed = trial(module, kind, root, stop)
                    assert stopped == (stop is not None)
                    if stopped:
                        assert v is None
                        assert reads == (1024 if kind == "parent" else stop)
                    else:
                        assert reads == 1024
                        for hour, out in v.items():
                            assert {r["run"]: r["report_sha256"] for r in out["reports"]} == expected[hour]
                        if exact is None:
                            exact = v
                        assert v == exact
                    samples[kind].append(elapsed); counts[kind].append(reads)
            result["scenarios"][label] = {k: dict(q(samples[k]),reports_read=counts[k][0],
                stopped=stop is not None) for k,_ in modules}
    return result
if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent", type=Path, required=True)
    p.add_argument("--rounds", type=int, default=15)
    a=p.parse_args()
    if not __debug__ or not 1<=a.rounds<=25: p.error("bounded rounds with asserts")
    print(json.dumps(run(a.parent,a.rounds),indent=2,sort_keys=True))
