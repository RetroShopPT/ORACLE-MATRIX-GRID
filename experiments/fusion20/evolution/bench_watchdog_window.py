"""Same 256 combinations per interval, synthetic data only."""
from datetime import timedelta
from bench_quarantine_signal import BASE, score
from quarantine_signal import assess
from watchdog_window import review


def measure(seconds):
    clock = (BASE + timedelta(seconds=seconds)).isoformat()

    def compare(pair, candidate):
        rows = [pair[0], dict(pair[1], observed=clock)]
        if candidate:
            return "quarantine" in (review(rows, now=clock)["latest_signals"] or ())
        return assess(rows, now=clock) == "review_required"

    return tuple(score(lambda p: compare(p, mode)) for mode in (False, True))


if __name__ == "__main__":
    for gap in (18, 300):
        print(gap, measure(gap))
