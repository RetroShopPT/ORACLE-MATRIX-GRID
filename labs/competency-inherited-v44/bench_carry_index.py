"""Paired, offline benchmark with synthetic inputs and two trusted snapshots.

Call compare with the baseline and candidate prepare_multigeneration modules.
Only the two modules under test differ. All other code and fixtures are shared.
"""
import gc
import hashlib
import json
from statistics import median
from time import perf_counter_ns
import tracemalloc
from unittest.mock import patch

from test_freeze_carry import project
import test_prepare_carry as fixture


def fingerprint(result):
    data = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def compare(before, after, size=1024, projector=project):
    if tracemalloc.is_tracing():
        raise RuntimeError("run in a fresh interpreter without memory tracing")
    elapsed, peaks = [[], []], [[], []]
    digests = set()
    for i in range(117):
        tracing = i >= 110
        for j in (i % 2, 1 - i % 2):
            with patch.object(fixture, "prep", (before, after)[j]):
                if tracing:
                    gc.collect()
                    tracemalloc.start()
                try:
                    start = perf_counter_ns()
                    result = fixture.exercise(projector, size=size)
                    duration = (perf_counter_ns() - start) / 1e6
                    if tracing:
                        peaks[j].append(tracemalloc.get_traced_memory()[1])
                    elif i >= 10:
                        elapsed[j].append(duration)
                finally:
                    if tracing:
                        tracemalloc.stop()
            digests.add(fingerprint(result))
            if len(digests) != 1 or len(result["novel"]) != 20 or len(result["regression"]) != 20:
                raise AssertionError("evaluation changed")
            del result
    summary = []
    for times, memory in zip(elapsed, peaks):
        times.sort()
        summary.append(dict(p50_ms=median(times), p95_ms=times[94], p99_ms=times[98],
                            median_peak_python_bytes=median(memory)))
    return dict(rows=size, digest=digests.pop(), baseline=summary[0], candidate=summary[1])


if __name__ == "__main__":
    # Run only with a reviewed local copy of the previous revision.
    import importlib.util
    from pathlib import Path
    import sys

    def load_baseline(folder):
        with patch.dict(sys.modules):
            for name in ("freeze_selection", "prepare_multigeneration"):
                spec = importlib.util.spec_from_file_location(name, folder / (name + ".py"))
                module = importlib.util.module_from_spec(spec)
                sys.modules[name] = module
                spec.loader.exec_module(module)
            return module

    baseline = load_baseline(Path(sys.argv[1]))
    for count in (1024, 8192):
        print(json.dumps(compare(baseline, fixture.prep, count)), flush=True)
