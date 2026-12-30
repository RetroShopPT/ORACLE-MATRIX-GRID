"""Offline-only. Compare strict acceptance and reasons on identical fixtures."""
import sys
import time
from collections import Counter

from bench_ext import reference
from v45_semantic_audit import execution


def fixtures(values):
    for word in (0, 1, 0x7fff, 0x8000, 0x8006, 0xfedc, 0xffff):
        d0 = 0x45670000 | word
        tag = f"RX{word:06X}"
        dst = values[word]
        right = f"{tag} {dst:08X}"
        for text, reason in (
            (right, "exact"),
            (tag, "format"),
            (right[:-2], "format"),
            (right + "?", "format"),
            (right + " " + right, "format"),
            (right.replace("RX", "RY"), "challenge"),
            (f"{tag} {dst ^ 1:08X}", "low"),
            (f"{tag} {dst ^ 0xffff0000:08X}", "upper"),
            (f"{tag} {d0:08X}", "upper"),
        ):
            yield (d0, tag, text), reason


def baseline(d0, tag, text):
    dst = execution("EXT.L D0", d0, 0)[1]
    return "exact" if text.strip() == f"{tag} {dst:08X}" else "unknown"


def run(binary, candidate=None):
    rows = tuple(fixtures(reference(binary)))
    modes = [("strict", baseline)]
    if candidate is not None:
        modes.append(("diagnostic", candidate))
    for label, fn in modes:
        got = [fn(*args) for args, _ in rows]
        print(label, len(rows), Counter(got), "correct reasons",
              sum(a == b for a, (_, b) in zip(got, rows)))
        assert all((a == "exact") == (b == "exact")
                   for a, (_, b) in zip(got, rows))
        if label == "diagnostic":
            assert got == [reason for _, reason in rows]
    samples = {name: [] for name, _ in modes}
    for i in range(31):
        for label, fn in modes[::1 if i % 2 else -1]:
            start = time.perf_counter_ns()
            for _ in range(100):
                for args, _ in rows:
                    fn(*args)
            samples[label].append((time.perf_counter_ns()-start)/100/1000)
    for label, series in samples.items():
        times = sorted(series)
        print(label, "us/batch p50 p95", round(times[15], 3), round(times[29], 3))


if __name__ == "__main__":
    from ext_reply import classify
    run(sys.argv[1], classify)
