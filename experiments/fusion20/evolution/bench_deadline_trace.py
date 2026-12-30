"""Paired synthetic replays with one identical monotonic clock per case."""
from statistics import median, quantiles
from time import perf_counter_ns
from stage_trace import StageTrace
from deadline_trace import DeadlineTrace


def cases():
    names = StageTrace.stages
    for i, stage in enumerate(names):
        following = names[(i + 1) % len(names)]
        yield [(stage, 31), (following, 1)], 0, stage
        yield [(stage, 5), (following, 10), (stage, 16)], 0, stage
        yield [(stage, 4), (following, 2)], 40, None
        yield [(stage, 3)], 0, None


def replay(candidate, sequence, cleanup_ms):
    tick = 0

    def clock():
        return tick * 1_000_000

    trace = DeadlineTrace(30, clock) if candidate else StageTrace(clock)
    for name, duration in sequence:
        trace.enter(name)
        tick += duration
    if candidate:
        trace.finish()
    tick += cleanup_ms
    result = trace.snapshot()
    if candidate:
        return result["budget_stage"]
    # Proxy under test: attribute elapsed overruns to the last observed stage.
    return result["stage"] if result["elapsed_ms"] >= 30 else None


def bench():
    rows = list(cases())
    samples = [[], []]
    for i in range(110):
        for flag in (i % 2, 1 - i % 2):
            start = perf_counter_ns()
            hits = sum(replay(flag, seq, delay) == expected
                       for seq, delay, expected in rows)
            elapsed = (perf_counter_ns() - start) / 1000
            if i >= 10:
                samples[flag].append(elapsed)
            if i == 0:
                print(flag, hits, len(rows))
    for sample in samples:
        print("us per batch", median(sample),
              quantiles(sample, n=100, method="inclusive")[94])


if __name__ == "__main__":
    bench()
