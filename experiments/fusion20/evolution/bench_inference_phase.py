"""Paired synthetic timing, including fixture setup. No backend requests."""
import json
from platform import python_version
from statistics import median
from time import perf_counter_ns

from inference_phase import observe
from test_inference_phase import CASES, measure, trial


def bench(case):
    values = [[], []]
    for i in range(52):
        for k in (i % 2, 1 - i % 2):
            observer = (None, observe)[k]
            start = perf_counter_ns()
            for _ in range(200):
                trial(case, observer)
            ns = (perf_counter_ns() - start) / 200
            if i >= 2:
                values[k].append(ns)
    return [dict(p50_ns=round(median(v)), p95_ns=round(sorted(v)[47]))
            for v in values]


if __name__ == "__main__":
    print(json.dumps(dict(python=python_version(), cases=len(CASES),
                          phase_reports=[measure(None), measure(observe)],
                          ok=bench("ok"), idle_timeout=bench("idle_timeout"))))
