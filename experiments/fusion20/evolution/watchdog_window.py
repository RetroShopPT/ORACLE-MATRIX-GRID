"""Offline pairs, oldest first. No probe, release or readiness decision."""
from quarantine_signal import _sample, _utc


def _router_failure(row):
    state = row.get("router")
    return type(state) is str and state in ("unavailable", "ollama_unavailable")


def review(rows, *, now):
    """Report adjacent observations including short rechecks. Preserve gaps.

    Each entry names the two source IDs, not two scheduled periods. Historical
    evidence never asserts that a fault persists. A gap does not suppress later
    valid pairs. The caller must pass the complete ordered suffix for one node.
    """
    if type(rows) not in (tuple, list) or not 1 <= len(rows) <= 1000:
        raise ValueError("invalid window")
    clock = _utc(now)
    pairs, gaps = [], []
    previous = None
    last_pair_at = None
    for pos, row in enumerate(rows):
        try:
            key, stamp, reservation = _sample(row)
            if stamp > clock:
                raise ValueError
        except (ValueError, KeyError, OverflowError):
            gaps.append(pos)
            previous = None
            continue
        if previous is not None:
            i, t, state, old = previous
            delta = (stamp - t).total_seconds()
            if key != i + 1 or not 0 < delta <= 360:
                gaps.append(pos)
            else:
                signals = []
                if state == reservation == "recovery_required":
                    signals.append("quarantine")
                # A successful HTTP exchange may report a failed backend.
                # Neither outcome implies a stopped process or permits recovery.
                if _router_failure(old) and _router_failure(row):
                    signals.append("router")
                if old.get("fusion") == row.get("fusion") == "unavailable":
                    signals.append("fusion")
                last_pair_at = pos
                pairs.append(dict(ids=(i, key), seconds=delta,
                                  short=delta < 240, signals=tuple(signals)))
        previous = key, stamp, reservation, row

    # Only the actual final pair can supply recent evidence. Earlier gaps
    # still require rechecking even if a later pair requires immediate review.
    current = None
    if (previous and last_pair_at == len(rows) - 1 and
            (clock - previous[1]).total_seconds() <= 360):
        current = pairs[-1]["signals"]
    return dict(pairs=pairs, gaps=gaps, latest_signals=current,
                recheck=bool(gaps) or current is None or
                previous[2] == "recovery_required" or
                any(previous[3].get(k) != "ready" for k in ("router", "fusion")))
