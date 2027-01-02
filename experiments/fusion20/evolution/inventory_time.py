"""Offline bounds for elapsed time covered by a set of completed requests."""
from collections import Counter


def _coverage(edges):
    active = union = parallel = previous = 0
    for at in sorted(edges):
        if active:
            union += at - previous
        if active >= 2:
            parallel += at - previous
        active += edges[at]
        previous = at
    return union, parallel


def bounds(rows, *, end_error, duration_error):
    """Return ((union_min, union_max), (parallel_min, parallel_max)) in ms.

    Supply (finish, duration) in integer ms for distinct events on one
    timeline. Both absolute error margins are inclusive. Values describe
    only the input events. No events or invalid input yields None.
    """
    if type(rows) not in (list, tuple) or not 1 <= len(rows) <= 10000:
        return None
    if any(type(x) is not int or x < 0 for x in (end_error, duration_error)):
        return None
    inner, outer = Counter(), Counter()
    for row in rows:
        if type(row) not in (list, tuple) or len(row) != 2:
            return None
        end, size = row
        if type(end) is not int or type(size) is not int or size <= 0:
            return None
        # The intersection of all possible spans is always covered.
        start = end - size
        latest_start = start + end_error + duration_error
        earliest_end = end - end_error
        if latest_start < earliest_end:
            inner[latest_start] += 1
            inner[earliest_end] -= 1
        outer[start - end_error - duration_error] += 1
        outer[end + end_error] -= 1
    low, high = _coverage(inner), _coverage(outer)
    return (low[0], high[0]), (low[1], high[1])
