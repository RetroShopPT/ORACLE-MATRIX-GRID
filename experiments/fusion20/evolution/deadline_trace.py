"""Measure the first crossing of a runtime budget, without owning the timeout.

Instantiate at entry to the timed coroutine. Call finish() in its finally,
before cleanup. The nominal budget is relative to that entry, not a reading
of asyncio's internal deadline. This diagnostic never changes control flow.
"""
from time import monotonic_ns
from stage_trace import StageTrace


class DeadlineTrace(StageTrace):
    def __init__(self, budget_ms, clock=monotonic_ns):
        if type(budget_ms) is not int or not 1 <= budget_ms <= 86_400_000:
            raise ValueError("invalid budget")
        super().__init__(clock)
        self._deadline = self._start + budget_ms * 1_000_000
        self._crossing = None
        self._frozen = None

    def _record(self, stage, now):
        if self._crossing is None and now >= self._deadline:
            self._crossing = stage

    def enter(self, stage):
        if self._frozen is not None:
            raise RuntimeError("trace closed")
        previous = self._current
        super().enter(stage)
        self._record(previous, self._last)

    def finish(self):
        """Freeze once. Capture no cleanup delay, exception text or payload."""
        if self._frozen is None:
            now = self._clock()
            self._record(self._current, now)
            totals = self._totals.copy()
            totals[self._current] = totals.get(self._current, 0) + now - self._last
            self._frozen = dict(
                stage=self._current,
                elapsed_ms=(now - self._start) // 1_000_000,
                stage_ms={k: v // 1_000_000 for k, v in totals.items()},
                budget_ms=(self._deadline - self._start) // 1_000_000,
                budget_stage=self._crossing,
                overrun_ms=max(0, now - self._deadline) // 1_000_000,
            )
        return self.snapshot()

    def snapshot(self):
        if self._frozen is None:
            return super().snapshot()
        return dict(self._frozen, stage_ms=self._frozen["stage_ms"].copy())
