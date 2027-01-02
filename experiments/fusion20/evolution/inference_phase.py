"""Experimental instrumentation of one synchronous, guarded inference.

The caller supplies the original guard and a trusted, non-blocking local
sink. The guard owns all decisions, admission, timeouts and cleanup.
Only failures produce a record. No retry, storage, network or lock access.
"""
from asyncio import CancelledError as AsyncCancelled
from concurrent.futures import CancelledError as FutureCancelled
from json import JSONDecodeError
from time import monotonic_ns
from urllib.error import HTTPError, URLError


def _failure(exc):
    if isinstance(exc, (AsyncCancelled, FutureCancelled)):
        return "cancelled"
    # HTTPError is also a URLError, and URLError is an OSError.
    if isinstance(exc, HTTPError):
        return "http_503" if type(exc.code) is int and exc.code == 503 else "http_other"
    if isinstance(exc, URLError):
        return "timeout" if isinstance(exc.reason, TimeoutError) else "transport"
    if isinstance(exc, TimeoutError):
        return "timeout"
    if isinstance(exc, JSONDecodeError):
        return "invalid_json"
    if isinstance(exc, OSError):
        return "os_error"
    return "other"


def observe(infer, root, execute, ready, idle, *, sink, **options):
    """Report the last observed boundary, never infer cause from a marker."""
    phase = "before_execute"
    checks = 0
    started = monotonic_ns()

    def run(*args, **kwargs):
        nonlocal phase
        phase = "execute"
        answer = execute(*args, **kwargs)
        phase = "after_execute"
        return answer

    def check():
        nonlocal phase, checks
        phase = "idle_check"
        checks += 1
        value = idle()
        # Do not coerce an unknown object to bool a second time.
        if value is True:
            phase = "after_idle"
        elif value is False:
            phase = "idle_unconfirmed"
        else:
            phase = "idle_unknown"
        return value

    try:
        return infer(root, run, ready, check, **options)
    # asyncio cancellation is outside Exception. Keep process-control
    # exceptions out of the sink and always re-raise the guard's cancellation.
    except (Exception, AsyncCancelled) as exc:
        # Only after the guard unwinds. Never pass the error, text or results.
        try:
            sink(dict(phase=phase, failure=_failure(exc), idle_checks=checks,
                      elapsed_ms=(monotonic_ns() - started) // 1_000_000))
        except AsyncCancelled:
            # Do not swallow a new async cancellation on an ordinary failure.
            if not isinstance(exc, (AsyncCancelled, FutureCancelled)):
                raise
        except Exception:
            # Telemetry is best effort. Preserve the original exception.
            pass
        raise
