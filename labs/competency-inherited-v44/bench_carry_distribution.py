"""Offline comparison with a trusted checkout of the original carry_quota.py."""
import gc
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns
import tracemalloc

from carry_quota import capacity
from commutative_carry_overlap import FAMILY


def cases():
    yield "empty", []
    yield "repeated", [FAMILY + (i % 256, i % 256) for i in range(8192)]
    pairs = [FAMILY + (b, a) for a in range(256) for b in range(a, 256)]
    yield "distinct", pairs[:8192]
    yield "triangle", pairs


def compare(before, after, keys):
    records = [[], []]
    peaks = [[], []]
    expected = before(iter(keys))
    for i in range(105):
        for j in (i % 2, 1 - i % 2):
            fn = (before, after)[j]
            if i >= 102:
                gc.collect()
                tracemalloc.start()
            try:
                start = perf_counter_ns()
                result = fn(iter(keys))
                elapsed = (perf_counter_ns() - start) / 1e6
                if i >= 102:
                    peaks[j].append(tracemalloc.get_traced_memory()[1])
                elif i >= 2:
                    records[j].append(elapsed)
            finally:
                if i >= 102:
                    tracemalloc.stop()
            if result != expected:
                raise AssertionError("different capacity report")
    output = {}
    for j, name in enumerate(("before", "after")):
        values = sorted(records[j])
        output[name] = dict(p50_ms=round(median(values), 5), p95_ms=round(values[94], 5),
                            p99_ms=round(values[98], 5), peak_bytes=median(peaks[j]))
    return dict(rows=len(keys), pairs=expected["canonical_distinct"], **output)


if __name__ == "__main__":
    if tracemalloc.is_tracing():
        raise RuntimeError("run without external tracing")
    spec = importlib.util.spec_from_file_location("baseline", Path(sys.argv[1]) / "carry_quota.py")
    baseline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(baseline)
    for name, keys in cases():
        print(json.dumps(dict(case=name, **compare(baseline.capacity, capacity, keys))), flush=True)
