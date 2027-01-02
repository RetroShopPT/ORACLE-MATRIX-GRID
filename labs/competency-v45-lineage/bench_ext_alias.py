"""Balanced positive and negative instruction controls, evaluation only."""
import re
import statistics
import time

LITERAL = re.compile(r"EXT\.L|SXTH", re.I | re.ASCII)


def controls():
    for dst in range(31):
        for src in range(31):
            regs = f"w{dst},w{src}"
            yield f"sxth {regs}", True
            yield f"sbfm {regs},#0,#15", True
            yield f"sbfx {regs},#0,#16", True
            yield f"sbfm {regs},#0,#16", False
            yield f"sbfx {regs},#0,#15", False
            yield f"sbfx {regs},#1,#16", False


def literal(prompt):
    return bool(LITERAL.search(prompt))


def compare(candidate=None):
    rows = tuple(controls())
    modes = [("literal", literal)]
    if candidate:
        modes.append(("aliases", candidate))
    timings = {name: [] for name, _ in modes}
    for i in range(31):
        for name, fn in modes[::1 if i % 2 == 0 else -1]:
            start = time.perf_counter_ns()
            hits = [bool(fn(q)) for q, _ in rows]
            timings[name].append((time.perf_counter_ns() - start) / 1e6)
            if not i:
                fn_count = sum(y and not h for h, (_, y) in zip(hits, rows))
                fp_count = sum(h and not y for h, (_, y) in zip(hits, rows))
                print(name, len(rows), sum(hits), fn_count, fp_count)
                if fn is candidate and (fn_count or fp_count):
                    raise AssertionError("incorrect coverage")
    for name, samples in timings.items():
        print(name, "ms P50/P95", statistics.median(samples), sorted(samples)[29])


if __name__ == "__main__":
    from ext_alias import mentions
    compare(mentions)
