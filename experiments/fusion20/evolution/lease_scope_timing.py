"""Experimental, passive timing for a caller-supplied lock context.

Neither acquires an extra lock nor changes its admission policy. No I/O,
logging or exception translation. Not an ownership detector. Read result
only after __enter__ fails or __exit__ completes.
"""
from dataclasses import dataclass
from time import perf_counter_ns


@dataclass(frozen=True)
class ScopeTiming:
    status: str
    enter_ns: int
    body_ns: int | None
    exit_ns: int | None
    scope_upper_ns: int | None
    body_raised: bool
    suppressed: bool | None


class TimedScope:
    """Single-use wrapper around an existing context manager.

    body_ns measures the body while the context is entered, not the
    exact OS lock hold. scope_upper_ns includes acquisition and release;
    it is a bound only if the underlying context really releases on exit.
    An exit failure never supplies a successful release bound.
    """

    def __init__(self, cm):
        self._cm = cm
        self._started = False
        self._entered = False
        self.result = None

    def __enter__(self):
        if self._started:
            raise RuntimeError("single-use timing scope")
        self._started = True
        self._start = perf_counter_ns()
        try:
            value = self._cm.__enter__()
        except BaseException:
            self.result = ScopeTiming(
                "enter_error", perf_counter_ns() - self._start,
                None, None, None, False, None)
            raise
        self._entry = perf_counter_ns()
        self._entered = True
        return value

    def __exit__(self, exc_type, exc, tb):
        if not self._entered:
            raise RuntimeError("scope not entered")
        self._entered = False
        body_end = perf_counter_ns()
        try:
            suppressed = self._cm.__exit__(exc_type, exc, tb)
        except BaseException:
            end = perf_counter_ns()
            self.result = ScopeTiming(
                "exit_error", self._entry - self._start,
                body_end - self._entry, end - body_end, None,
                exc_type is not None, None)
            raise
        end = perf_counter_ns()
        # Do not evaluate the truth of an arbitrary __exit__ return value:
        # the caller's with statement does so, and may itself raise.
        self.result = ScopeTiming(
            "exit_returned", self._entry - self._start,
            body_end - self._entry, end - body_end, end - self._start,
            exc_type is not None,
            suppressed if type(suppressed) is bool else None)
        return suppressed
