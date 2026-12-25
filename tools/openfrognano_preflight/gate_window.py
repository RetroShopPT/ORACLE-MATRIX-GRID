"""Bounded one-shot wait for an existing cooperative resource gate."""
import time


def await_window(allowed, stop, seconds, interval=8, clock=time.monotonic,
                 sleep=time.sleep):
    """No lease is claimed; grant only a positive observation before deadline.

    No work, lock holding, or background scheduler occurs during the wait.
    A pause or an existing staging owner is terminal for the current attempt.
    """
    if seconds <= 0 or interval <= 0:
        raise ValueError("positive wait bounds required")
    deadline = clock() + seconds
    while clock() < deadline:
        if stop():
            return False
        if allowed():
            return not stop() and clock() < deadline
        remaining = deadline - clock()
        if remaining <= 0:
            return False
        sleep(min(interval, remaining))
    return False
