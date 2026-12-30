"""Paired synthetic timing benchmark, no broker or files."""
import asyncio
from statistics import median, quantiles
from time import perf_counter_ns
from test_stage_trace import replay, StageTrace


async def main():
    timings = [[], []]
    for i in range(32):
        for candidate in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            rows = [await replay(n, StageTrace() if candidate else None)
                    for n in range(10)]
            elapsed = (perf_counter_ns() - start) / 1e6
            assert all(r["status"] == "failed" and r["error"] == "TimeoutError"
                       for r in rows)
            correct = sum(r.get("stage") == s for r, s in zip(rows, StageTrace.stages))
            assert correct == 10 * candidate
            if i:
                timings[candidate].append(elapsed)
    for series in timings:
        print("ms per batch", median(series), quantiles(series, n=100, method="inclusive")[94])


if __name__ == "__main__":
    asyncio.run(main())
