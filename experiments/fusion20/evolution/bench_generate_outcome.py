"""Synthetic, deterministic control and cancellation windows. No inference."""
from itertools import product
from generate_outcome import classify
from startup_phases import phases


def windows():
    for start, lag, span, err, delta in product(
            (0, 1000, 3500), (1, 150, 5000), (7, 45000, 62400, 98000),
            (False, True), (0, 80)):
        load = start + lag + 1
        end = load + span
        rows = [(start, "start", 0)]
        if err:
            rows.append((start + 1, "waiting_error", 0))
        rows.append((load, "loading", 0))
        duration = end - start
        ready = rows + [(end, "ready", duration)]
        if delta:
            ready.append((end + delta, "ready", duration + delta))
        final = end + delta + 200
        for code in (200, 500):
            yield ready + [(final, "generate", code)], ("ready_http_" + str(code), span, duration)
        cancel = rows + [(end, "closed", 0), (end + delta + 1, "failed", 0)]
        yield cancel + [(final, "generate", 499)], ("closed_before_ready", span, None)


def measure():
    total = correct = previous = controls = 0
    for rows, expected in windows():
        total += 1
        at, _, code = rows[-1]
        result = classify([(t, k) for t, k, _ in rows[:-1]], code,
                          complete=True, isolated=True)
        correct += result == expected
        # The old contract only handles completed chat requests.
        if code == 200:
            controls += 1
            old = phases(at, rows[:-1] + [(at, "chat", code)])
            previous += old is not None and old[2] == expected[1]
    return total, correct, controls, previous


if __name__ == "__main__":
    print("total, correct, paired completed controls, previous correct", measure())
