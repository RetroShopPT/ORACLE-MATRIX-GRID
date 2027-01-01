"""Offline screen for impossible LSR replay windows. No clock, leases or actions."""
from decimal import Decimal
from math import ceil


def seconds(x):
    if type(x) not in (int, float) or not 0 <= x <= 86400:
        raise ValueError("invalid timestamp or duration")
    return Decimal(str(x))


def replay(first, count, cycles, reports, *, budget=100, after=False):
    """Integer-second grid. Report times relative to the start of the first slot.

    Use only cycles known to hold the coordinator lock over a 75 s read retry.
    Require evidence of final publication. Its timestamp is a proxy, not release.
    Return counts of hypothetical starts, never dispatch or availability.
    """
    if (type(first) is not int or first < 0 or type(count) is not int
            or not 1 <= count <= 240 or type(budget) is not int
            or not 1 <= budget <= 100 or type(after) is not bool):
        raise ValueError("invalid scope")
    if len(cycles) != count or not reports:
        raise ValueError("incomplete input")
    busy = []
    previous = -1
    prior_id = None
    for run_id, end, runtime in reports:
        if type(run_id) is not int or (prior_id is not None and run_id != prior_id + 1):
            raise ValueError("non-contiguous run IDs")
        prior_id = run_id
        stop, elapsed = seconds(end), seconds(runtime)
        if stop <= previous or not elapsed:
            raise ValueError("duplicate, unordered or empty run")
        # A second of uncertainty on both sides, including rounding.
        busy.append((stop - elapsed - 1, stop + 1))
        previous = stop
    if previous < count * 300:
        raise ValueError("right edge not observed")

    result = []
    for i, (slot, observed, written, state, retry) in enumerate(cycles):
        if (type(slot) is not int or slot != first + i or state != "deferred"
                or retry not in ("checked", "deferred")
                or type(observed) is not int or not 0 <= observed <= 151
                or not observed + 75 <= seconds(written) < 300):
            raise ValueError("unqualified cycle")
        # Existing open interval (152,190) or counterfactual after final file.
        finish = seconds(written) + 1
        lo = ceil(finish) if after else 153
        hi = 290 - budget if after else 189
        possible = clear = 0
        for offset in range(lo, hi + 1):
            if offset < finish:
                continue
            possible += 1
            start = 300 * i + offset
            if all(start + budget <= left or start >= right for left, right in busy):
                clear += 1
        result.append((possible, clear))
    return result
