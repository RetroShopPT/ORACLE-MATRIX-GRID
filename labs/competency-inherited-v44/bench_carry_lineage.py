"""Measure the same synthetic exposure with global and per-band counts."""
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from diagnostic_exposure import diagnose_exposure
from lineage import sha
from test_carry_distribution import concentrated
from test_diagnostic_exposure import DiagnosticTests


def trusted_module(folder, name):
    spec = importlib.util.spec_from_file_location(name, folder / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def benchmark(folder):
    old = trusted_module(folder, "diagnostic_exposure").diagnose_exposure
    quota = trusted_module(folder, "carry_quota").capacity
    fixture = DiagnosticTests()
    fixture.setUp()
    try:
        fixture.wrong_anchor()
        args = (fixture.r, fixture.paths[-1].name, sha(fixture.paths[-1] / "report.json"),
                "r", fixture.previous, concentrated(256, 123))

        def previous():
            keys = []

            def record(row):
                keys.append(row["key"])
                return row["key"]

            result = old(*args, record)
            # Previously this report required a separate capacity call.
            result["carry_quota_known_lineage_all_splits"] = quota(keys)
            return result

        def candidate():
            return diagnose_exposure(*args, lambda row: row["key"])

        expected = previous()
        times = [[], []]
        for i in range(102):
            for j in (i % 2, 1 - i % 2):
                run = (previous, candidate)[j]
                start = perf_counter_ns()
                report = run()
                elapsed = (perf_counter_ns() - start) / 1e6
                if report != expected:
                    raise AssertionError("exposure report changed")
                if i >= 2:
                    times[j].append(elapsed)
        return [dict(p50_ms=median(t), p95_ms=sorted(t)[94], p99_ms=sorted(t)[98])
                for t in times]
    finally:
        fixture.tearDown()


if __name__ == "__main__":
    print(json.dumps(benchmark(Path(sys.argv[1]))))
