"""Paired CPU microbenchmark on reproducible test fixtures, no real banks."""
import json
from statistics import median
from time import perf_counter_ns

from legacy_field_coverage import generate, measure
from test_legacy_field_coverage import witness


def run():
    reference = generate([], 91)
    # Changing the seed varies operands but can repeat effective values.
    banks = {"direct": generate([], 92)[:500],
             "excluded": generate(reference, 92)[:500]}
    samples = {k: [] for k in banks}
    baseline = {k: measure(reference, y, witness) for k, y in banks.items()}
    for i in range(31):
        for name in (list(banks) if i % 2 == 0 else list(reversed(banks))):
            start = perf_counter_ns()
            report = measure(reference, banks[name], witness)
            samples[name].append((perf_counter_ns() - start) / 1e6)
            if report != baseline[name] or report["independent_checked"] != 1028:
                raise ValueError("unexpected paired measurement")
    if baseline["excluded"]["exclusive_geometries"] != 500:
        raise ValueError("coverage regression")
    return {name: {"p50_ms": round(median(ms), 3),
                   "p95_ms": round(sorted(ms)[29], 3),
                   "rounds": len(ms),
                   "shared_rows": baseline[name]["baseline_colliding_rows"],
                   "geometries": baseline[name]["exclusive_geometries"]}
            for name, ms in samples.items()}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True))
