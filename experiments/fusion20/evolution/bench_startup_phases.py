"""Offline baseline and candidate. Synthetic, integer milliseconds only."""
from itertools import product
from startup_window import startup_ms


def windows():
    for start, lag, loading, tail, repeat, mask in product(
            (50, 900), (40, 260, 1000), (600, 4500, 98000),
            (500, 3000), (0, 120), range(8)):
        ready = start + lag + loading
        end = ready + tail
        rows = [(start, "start", 0), (start + lag, "loading", 0),
                (ready, "ready", lag + loading)]
        if repeat:
            rows.append((ready + repeat, "ready", lag + loading + repeat))
        counts = tuple((mask >> i) & 1 for i in range(3))
        for include, stamp in zip(counts, (start - 20, ready - 90, end - 80)):
            if include:
                rows.append((stamp, "gpu_timeout", 0))
        rows.append((end, "chat", 200))
        yield end, sorted(rows), (lag + loading, lag, loading, counts)


def baseline(elapsed, rows):
    # Existing contract needs only the normalized start/ready/chat projection.
    startup = startup_ms(elapsed, [r for r in rows if r[1] in
                                   ("start", "ready", "chat")])
    return startup, None, None, None


def measure(fn):
    total = first = split = classified = 0
    for end, rows, expected in windows():
        total += 1
        result = fn(end, rows)
        if result is None:
            continue
        first += result[0] == expected[0]
        split += result[1:3] == expected[1:3]
        classified += result[3] == expected[3]
    return total, first, split, classified


if __name__ == "__main__":
    print("windows, startup, split, timeout bins")
    print("baseline", measure(baseline))
    from startup_phases import phases
    print("candidate", measure(phases))
