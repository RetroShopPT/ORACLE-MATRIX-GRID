"""Run from either snapshot with the same test fixtures and trusted projector."""
import json
from statistics import median
from time import perf_counter_ns

from test_freeze_carry import project, scores
from test_prepare_carry import exercise


def benchmark(projector=project):
    elapsed = []
    for i in range(110):
        start = perf_counter_ns()
        result = exercise(projector, size=1024)
        ms = (perf_counter_ns() - start) / 1e6
        if len(result["novel_cases"]) != 20 or len(result["regression_cases"]) != 20:
            raise AssertionError("unexpected number of cases")
        if i >= 10:
            elapsed.append(ms)
    elapsed.sort()
    return dict(scores=scores(projector), p50_ms=median(elapsed),
                p95_ms=elapsed[94], p99_ms=elapsed[98])


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))
