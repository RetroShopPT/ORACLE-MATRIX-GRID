"""Synthetic comparison. No network, log files or input from a live service."""
from itertools import product


def cases():
    for delay, start, duration, repeat in product(
            (0, 10, 70, 180), (100, 2000, 4100), (470, 4500, 61000, 104500),
            (0, 100, 230)):
        ready = start + delay + duration
        end = ready + repeat + 1200
        events = [[start, "start", 0], [ready, "ready", duration]]
        if repeat:
            events.append([ready + repeat, "ready", duration + repeat])
        events.append([end, "chat", 200])
        yield end + 300, events, duration


def additive(elapsed_ms, events):
    return sum(value for _, label, value in events if label == "ready")


def score(fn):
    exact = excess = impossible = n = 0
    for elapsed, events, expected in cases():
        actual = fn(elapsed, events)
        n += 1
        exact += actual == expected
        if actual is not None:
            excess += actual > expected
            impossible += actual > elapsed
    return dict(n=n, exact=exact, overcount=excess, exceeds_request=impossible)


if __name__ == "__main__":
    print("additive", score(additive))
    from startup_window import startup_ms
    print("first_verified", score(startup_ms))

