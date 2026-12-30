"""Synthetic, no network. Run from the evolution experiment directory."""
from collections import Counter
from router_observation import observe


def baseline(read, clock):
    explicit = False

    def adapter(signal):
        nonlocal explicit
        payload = read(signal, 5000)
        if signal == "router" and isinstance(payload, dict):
            explicit = payload.get("status") == "ollama_unavailable"
        return payload

    records, _ = observe(adapter, clock=clock)
    return records, explicit


def replay(strategy, latency, *, inventory=6000, status="ollama_unavailable"):
    now = 0
    calls = []

    def read(key, budget_ms):
        nonlocal now
        calls.append((key, budget_ms))
        delay = {"router": latency, "tagsB": inventory}.get(key, 1)
        now += min(delay, budget_ms)
        if delay >= budget_ms:
            raise TimeoutError
        if key == "router":
            return {"status": status}
        if key == "fusion":
            return {"status": "ready"}
        return {"models": []}

    records, explicit = strategy(read, lambda: now * 1_000_000)
    return records, explicit, calls, now


def measure(strategy):
    totals = Counter()
    for latency in range(6000, 8000, 20):
        events, explicit, calls, ms = replay(strategy, latency)
        totals["explicit"] += int(explicit)
        totals["ms"] += ms
        totals["calls"] += len(calls)
        totals["samples"] += 1
        if events[-1].signal != "fusion":
            raise AssertionError
    return dict(totals)


if __name__ == "__main__":
    print("baseline", measure(baseline))
    from router_budget import diagnose
    print("candidate", measure(diagnose))
