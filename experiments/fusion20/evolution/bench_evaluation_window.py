"""Paired synthetic timing model; not a replay of a live lock-owner trace."""
import json
from evaluation_window import Window, training_should_defer, evaluation_authorized

HORIZON = 1200
FIRST = 300
TARGET = 600
EVAL_DURATION = 30


def simulate(phase, train_duration, *, cooperative, cancellation=None, gate_off=None,
             trainers=1):
    """Same fixed arrivals, single non-preemptive lease and workload in both arms.

    Evaluate only the first failed slot and its next scheduled opportunity.
    Training wins ties (conservative), even at the evaluation slot.
    """
    until = 0
    intervals = []
    skipped = 0
    first_blocked = None
    target_success = False
    window = None
    consumed = False
    for now in range(HORIZON):
        gate = gate_off is None or not gate_off[0] <= now < gate_off[1]
        cancelled = cancellation is not None and now >= cancellation
        # Both separate trainer arrivals share one lease. No extra arrivals.
        arrivals = sum((now - (phase + i * 17) % 60) % 60 == 0
                       for i in range(trainers))
        for _ in range(arrivals):
            if now < until or not gate:
                continue
            if cooperative and training_should_defer(
                window, now=now, epoch="boot-A", gates_clear=gate,
                lease_held=True, cancelled=cancelled, consumed=consumed):
                skipped += 1
                continue
            until = now + train_duration
            intervals.append((now, until, "train"))
        if now == FIRST:
            first_blocked = now < until
            if first_blocked and gate and cooperative:
                window = Window("request-A", "boot-A", FIRST, TARGET)
            elif gate and not first_blocked:
                until = now + EVAL_DURATION
                intervals.append((now, until, "eval"))
        if now == TARGET and first_blocked and gate and now >= until:
            if not cooperative or evaluation_authorized(
                window, now=now, epoch="boot-A", gates_clear=gate,
                lease_held=True, cancelled=cancelled, consumed=consumed):
                target_success = True
                consumed = True
                until = now + EVAL_DURATION
                intervals.append((now, until, "eval"))
        # No request renewal, no new task, no lease held while waiting.
    assert all(a[1] <= b[0] for a, b in zip(intervals, intervals[1:]))
    return {"first_blocked": first_blocked, "target_success": target_success,
            "completed_train": sum(k == "train" and e <= HORIZON for _, e, k in intervals),
            "skipped": skipped, "intervals": intervals}


def measure():
    groups = {}
    for trainers in (1, 2):
        for duration in (29, 59, 61, 89, 119, 179, 239, 299, 301, 599):
            row = {"paired": 0, "baseline_completed": 0, "candidate_completed": 0,
                   "baseline_batches": 0, "candidate_batches": 0, "max_skip": 0}
            for phase in range(60):
                a = simulate(phase, duration, cooperative=False, trainers=trainers)
                b = simulate(phase, duration, cooperative=True, trainers=trainers)
                assert a["first_blocked"] == b["first_blocked"]
                if not a["first_blocked"]:
                    assert a == b
                    continue
                row["paired"] += 1
                for name, result in (("baseline", a), ("candidate", b)):
                    row[name+"_completed"] += result["target_success"]
                    row[name+"_batches"] += result["completed_train"]
                row["max_skip"] = max(row["max_skip"], b["skipped"])
            groups[f"{trainers}x{duration}"] = row
    return groups


if __name__ == "__main__":
    groups = measure()
    summed = {k: sum(row[k] for row in groups.values()) for k in next(iter(groups.values())) if k != "max_skip"}
    summed["max_skip"] = max(row["max_skip"] for row in groups.values())
    print(json.dumps({"scope": "synthetic", "groups": groups, "total": summed}, indent=2))
