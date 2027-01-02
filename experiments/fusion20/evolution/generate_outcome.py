"""Offline evidence for one generate attempt. Never initiates or blocks a retry."""
from typing import NamedTuple


class Outcome(NamedTuple):
    phase: str
    observed_loading_ms: int
    ready_ms: int | None


def classify(rows, http_status, *, complete, isolated):
    """Use ordered engine events (ms) and a separately matched HTTP result.

    Caller checks trace completeness, ownership, clock and request boundaries.
    A closed connection gives a censored interval, not a time to readiness.
    """
    if complete is not True or isolated is not True:
        return None
    if type(http_status) is not int or http_status not in (200, 499, 500):
        return None
    if type(rows) not in (list, tuple) or not 3 <= len(rows) <= 5:
        return None
    previous = -1
    times, names = [], []
    for row in rows:
        if type(row) not in (list, tuple) or len(row) != 2:
            return None
        at, event = row
        if type(at) is not int or type(event) is not str or at <= previous:
            return None
        previous = at
        times.append(at)
        names.append(event)
    if names[0] != "start":
        return None
    index = 2 if names[1] == "waiting_error" else 1
    if names[index] != "loading":
        return None
    tail = names[index + 1:]
    if http_status == 499 and tail == ["closed", "failed"]:
        return Outcome("closed_before_ready", times[index + 1] - times[index], None)
    if http_status in (200, 500) and tail in (["ready"], ["ready", "ready"]):
        ready = times[index + 1]
        phase = "ready_http_200" if http_status == 200 else "ready_http_500"
        return Outcome(phase, ready - times[index], ready - times[0])
    return None
