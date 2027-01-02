"""Count explicit router failures on a fixed paired grid. No live requests."""
from itertools import product
from bench_quarantine_signal import STATES, sample
from watchdog_window import review

STATUS = ("ready", "unavailable", "ollama_unavailable", None, "unknown")
BAD = {"unavailable", "ollama_unavailable"}


def measure(run=review):
    tp = fp = fn = tn = 0
    for a, b, x, y, u, v in product(STATES, STATES, STATUS, STATUS,
                                   STATUS[:2], STATUS[:2]):
        rows = [sample(0, a, x, u), sample(1, b, y, v)]
        result = run(rows, now=rows[1]["observed"])
        signals = result["latest_signals"]
        if (("quarantine" in signals) != (a == b == "recovery_required")
                or ("fusion" in signals) != (u == v == "unavailable")):
            raise AssertionError("independent channel changed")
        hit = "router" in signals
        if x in BAD and y in BAD:
            tp += int(hit)
            fn += int(not hit)
        else:
            tn += int(not hit)
            fp += int(hit)
    return tp, fp, fn, tn


if __name__ == "__main__":
    print(measure())
