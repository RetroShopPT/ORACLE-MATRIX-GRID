"""Synthetic pairs only. Run in the evolution experiment directory."""
from itertools import product
from datetime import datetime, timedelta, timezone

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
STATES = ("none", "active_or_lock_unavailable", "recovery_required", "released")


def sample(i, state, router="ready", fusion="ready"):
    return {"id": 10+i, "observed": (BASE + timedelta(seconds=i*300)).isoformat(),
            "quarantine": state != "none", "reservation_state": state,
            "router": router, "fusion": fusion}


def families():
    for a, b, x, y, z, w in product(STATES, STATES, *(("ready", "unavailable"),)*4):
        yield (sample(0, a, x, z), sample(1, b, y, w)), a == b == STATES[2]


def score(rule):
    tp = fp = fn = tn = 0
    for pair, target in families():
        detected = rule(pair)
        if target:
            if detected:
                tp += 1
            else:
                fn += 1
        elif detected:
            fp += 1
        else:
            tn += 1
    return tp, fp, fn, tn


def router_only(pair):
    return all(r["router"] == "unavailable" for r in pair)


if __name__ == "__main__":
    print("TP FP FN TN")
    print("router proxy", score(router_only))
    from quarantine_signal import assess
    print("reservation", score(lambda p: assess(p, now=p[1]["observed"]) == "review_required"))
