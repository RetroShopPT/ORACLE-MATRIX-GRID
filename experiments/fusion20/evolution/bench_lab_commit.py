"""Paired timings with local synthetic IDs only. Includes close and cleanup."""
from math import ceil
from statistics import median
from time import perf_counter_ns

from lab_commit import commit, scratch_results


def run(mode, size):
    start = perf_counter_ns()
    durations = []
    with scratch_results(mode) as (db, _):
        for key in range(size):
            before = perf_counter_ns()
            if not commit(db, key):
                raise RuntimeError("missing insertion")
            durations.append(perf_counter_ns() - before)
        if commit(db, 0):
            raise RuntimeError("duplicate")
        if db.execute("SELECT * FROM results ORDER BY id").fetchall() != [
            (i, i*i) for i in range(size)
        ]:
            raise RuntimeError("wrong rows")
    return perf_counter_ns() - start, durations


def summary(ns):
    return [round(x/1e6, 4) for x in (median(ns), sorted(ns)[ceil(.95*len(ns))-1])]


def bench():
    modes = ("DELETE", "WAL")
    totals, commits = ({m: [] for m in modes} for _ in range(2))
    for i in range(-2, 34):
        size = 8 + i % 17
        for m in modes[::1 if i % 2 else -1]:
            total, times = run(m, size)
            if i >= 0:
                totals[m].append(total)
                commits[m].extend(times)
    return {m: dict(batches=len(totals[m]), rows=len(commits[m]),
                    total_ms=summary(totals[m]), commit_ms=summary(commits[m]))
            for m in modes}


if __name__ == "__main__":
    print(bench())
