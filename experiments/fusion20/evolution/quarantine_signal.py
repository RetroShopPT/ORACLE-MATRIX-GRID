"""Read-only preflight for two recent local watchdog observations.

Rows are trusted projections of watchdog.id, watchdog.observed (UTC) and
the two reservation fields from detail. Never infer ownership or release.
"""
from datetime import datetime, timedelta

_REVIEW = "recovery_required"
_VALID = {"none", "active_or_lock_unavailable", "released", _REVIEW}


def _utc(value):
    if type(value) is not str or len(value) > 40 or "T" not in value:
        raise ValueError
    t = datetime.fromisoformat(value)
    if t.utcoffset() != timedelta(0):
        raise ValueError
    if value.replace("Z", "+00:00") != t.isoformat():
        raise ValueError
    return t


def _sample(row):
    if type(row) is not dict:
        raise ValueError
    key, state = row["id"], row["reservation_state"]
    if type(key) is not int or not 1 <= key < 2**63:
        raise ValueError
    if type(state) is not str or state not in _VALID:
        raise ValueError
    if row["quarantine"] is not (state != "none"):
        raise ValueError
    return key, _utc(row["observed"]), state


def assess(rows, *, now):
    """Review signal only. An absent signal never certifies service health."""
    if type(rows) not in (tuple, list) or len(rows) != 2:
        return "unknown"
    try:
        i, a, first = _sample(rows[0])
        j, b, last = _sample(rows[1])
        age = (_utc(now) - b).total_seconds()
    except (ValueError, KeyError, OverflowError):
        return "unknown"
    if j != i+1 or not 240 <= (b-a).total_seconds() <= 360 or not 0 <= age <= 360:
        return "unknown"
    if last != _REVIEW:
        return "no_repeat"
    return "review_required" if first == _REVIEW else "check_next"
