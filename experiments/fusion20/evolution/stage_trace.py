"""Bounded in-memory stage timings. No I/O, task creation or retries."""
from time import monotonic_ns


class StageTrace:
    stages = ("setup", "broker", "connect", "stream", "publish",
              "subscribe", "fetch", "commit", "ack", "verify")

    def __init__(self, clock=monotonic_ns):
        self._clock = clock
        self._start = self._last = clock()
        self._current = "setup"
        self._totals = {}

    def enter(self, stage):
        if type(stage) is not str or stage not in self.stages:
            raise ValueError("invalid stage")
        now = self._clock()
        name = self._current
        self._totals[name] = self._totals.get(name, 0) + now - self._last
        self._current, self._last = stage, now

    def snapshot(self):
        now = self._clock()
        times = self._totals.copy()
        name = self._current
        times[name] = times.get(name, 0) + now - self._last
        return {"stage": name, "elapsed_ms": (now - self._start) // 1_000_000,
                "stage_ms": {k: v // 1_000_000 for k, v in times.items()}}
