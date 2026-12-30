"""Diagnostic only. Trusted read(signal, budget_ms) must enforce a total
deadline per operation, return decoded successful HTTP payloads and raise
TimeoutError on deadline. A socket inactivity timeout alone is insufficient.
No retries, scheduling, recovery or availability decisions here.
"""
from time import monotonic_ns

from router_observation import observe


def diagnose(read, clock=monotonic_ns):
    """Report an explicit backend failure independently of router readiness.

    In the default sequential order a failed tagsB omits psB. Only a
    tagsB timeout can transfer 3 s of that unused 5 s allowance. Never
    transfer time between runs, on refusal, or after a successful inventory.
    """
    timed_out = False
    explicit = False

    def adapter(signal):
        nonlocal timed_out, explicit
        budget = 8000 if signal == "router" and timed_out else 5000
        try:
            payload = read(signal, budget)
        except TimeoutError:
            if signal == "tagsB":
                timed_out = True
            raise
        if signal == "router" and type(payload) is dict:
            explicit = payload.get("status") == "ollama_unavailable"
        return payload

    records, _ = observe(adapter, clock=clock)
    return records, explicit
