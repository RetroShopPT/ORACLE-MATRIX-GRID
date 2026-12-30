"""Paired synthetic replays with the same nominal time limit."""
import json
from time import perf_counter_ns

from bench_router_gap import make_case
from router_gap import review

INSTANCE = "12345678-9abc-4def-9123-123456789abc"


def event(code, at, **changes):
    return dict(dict(code=code, at=at, instance=INSTANCE), **changes)


def baseline(*args, events, **kwargs):
    return review(*args, **kwargs)


def cases():
    start = event(100, 30000)
    logon = event(119, 29999)
    manual = event(110, 29999)
    timer = event(329, 31201)
    request = event(330, 31201)
    failure = event(202, 31201)
    generic = event(111, 31202)
    yield [logon, start, timer, generic], ("logon", "timeout_event")
    yield [start, timer], ("unknown", "timeout_event")
    yield [manual, start, request], ("on_demand", "request_event")
    yield [logon, start, request], ("logon", "request_event")
    yield [start, failure], ("unknown", "action_failure_event")
    yield [manual, start, failure], ("on_demand", "action_failure_event")
    yield [manual, start, generic], ("on_demand", "unspecified")
    yield [logon, start, generic], ("logon", "unspecified")
    yield [start, event(331, 30002)], ("unknown", "timer_setup_failed")
    for bad in (None, [], [timer], [start, timer, request], [manual, start, timer],
                [start, event(331, 30001), timer], [logon, manual, start, timer],
                [start, event(329, 31100)], [start, event(329, 31401)],
                [start, event(329, 31202, instance="a"*36)], [timer, start],
                [start, timer, timer], [start, event(332, 31202)]):
        yield bad, ("unknown", "unknown")


def replay(fn, events):
    args, rows = make_case([True]*8)
    return fn(*args, watchdog=rows, budget_seconds=280, worker_max_age=120,
              task_start=30000, limit_seconds=1200, events=events)


def score(fn):
    correct = wrong = missed = unsafe = total = 0
    for events, expected in cases():
        out = replay(fn, events)
        actual = (out.get("launch", "unknown"), out.get("task_evidence", "unknown"))
        total += 1
        correct += actual == expected
        wrong += actual != expected and actual != ("unknown", "unknown")
        missed += actual != expected and actual == ("unknown", "unknown")
        unsafe += bool(out["cause_proven"] or out["automatic_recovery_allowed"]
                       or out["lease_available"] is not None)
    return dict(total=total, correct=correct, wrong=wrong, missed=missed, unsafe=unsafe)


def paired():
    from task_evidence import review_task
    times = {baseline: [], review_task: []}
    batch = list(cases())
    for i in range(204):
        for fn in (baseline, review_task)[::1 if i % 2 else -1]:
            then = perf_counter_ns()
            for events, _ in batch:
                replay(fn, events)
            if i >= 4:
                times[fn].append(perf_counter_ns()-then)
    return {f.__name__: dict(score(f), batch_us={f"p{q}": sorted(samples)[2*q-1]/1000
            for q in (50, 95, 99)}) for f, samples in times.items()}


if __name__ == "__main__":
    print(json.dumps(paired()))
