"""Read-only decomposition of one complete, isolated startup trace."""
from startup_window import startup_ms


def phases(window_ms, rows):
    """Return reported startup, two observed spans and three timeout counts.

    All times in integer ms relative to the same wall-clock origin. Require
    trusted normalization and complete, unambiguous correlation upstream.
    Counts describe log entries only. Never infer GPU time, TTFT or health.
    """
    if type(window_ms) is not int or window_ms <= 0:
        return None
    if type(rows) not in (tuple, list) or not 4 <= len(rows) <= 64:
        return None
    core = []
    bins = [0, 0, 0]
    start = loading = ready = None
    previous = -1
    saw_error = False
    for row in rows:
        if type(row) not in (list, tuple) or len(row) != 3:
            return None
        at, kind, value = row
        if type(at) is not int or type(kind) is not str or type(value) is not int:
            return None
        if not previous < at <= window_ms:
            return None
        previous = at
        if kind == "gpu_timeout":
            if value != 0:
                return None
            bins[0 if start is None else 1 if ready is None else 2] += 1
            continue
        if kind == "waiting_error":
            if value or start is None or loading is not None or saw_error:
                return None
            saw_error = True
            continue
        if kind == "loading":
            if start is None or loading is not None or ready is not None or value:
                return None
            loading = at
            continue
        if kind == "start":
            start = at
        if kind == "ready" and ready is None:
            ready = at
        core.append(row)
    if rows[-1][1] != "chat" or loading is None:
        return None
    reported = startup_ms(window_ms, core)
    if reported is None:
        return None
    return reported, loading - start, ready - loading, tuple(bins)
