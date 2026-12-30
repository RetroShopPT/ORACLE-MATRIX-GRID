"""Replay paired synthetic durations with a virtual monotonic clock."""
from math import ceil
import json

from router_observation import observe

SIGNALS = ("tagsA", "psA", "tagsB", "psB", "router", "fusion")


def replay(durations, early):
    elapsed = 0
    alerts = []

    def read(key):
        nonlocal elapsed
        elapsed += durations[key]
        if key == "router":
            raise ConnectionRefusedError
        if key == "fusion":
            return {"status": "ready"}
        return {"models": []}

    records, delivered = observe(read, early=early, notify=alerts.append,
                                 clock=lambda: elapsed)
    if not delivered or len(alerts) != 1 or len(records) != len(SIGNALS):
        raise AssertionError("incomplete observation")
    return alerts[0].elapsed_ns, elapsed


def run():
    report = {}
    for early in (False, True):
        # Same 100 synthetic traces, no data from any machine.
        pairs = [replay(dict(zip(SIGNALS, [v * 10**6 for v in
                        (10, 5, 15, ms, 2000, 3)])), early)
                 for ms in range(10, 2010, 20)]
        report["early" if early else "baseline"] = {
            label: [sorted(values)[ceil(len(values)*q/100)-1] / 1e6
                    for q in (50, 95, 99)]
            for label, values in zip(("signal_ms", "total_ms"), zip(*pairs))
        }
    return report


if __name__ == "__main__":
    print(json.dumps(run()))
