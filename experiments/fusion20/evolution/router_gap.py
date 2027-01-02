"""Offline diagnostic refinement. Never act on a marker, PID or task."""
from inference_gap import diagnose, _seconds
from lease_health import INTERVAL_SECONDS, MAX_SLOTS


def _transition(rows, before, after):
    """Last ready observation followed by at least two unavailability samples."""
    if type(rows) is not list or not 3 <= len(rows) <= MAX_SLOTS:
        return False
    previous = None
    for i, row in enumerate(rows):
        if type(row) is not dict:
            return False
        key = row.get("id")
        if type(key) is not int or key <= 0:
            return False
        try:
            t = _seconds(row.get("at"))
        except ValueError:
            return False
        if not before["marker_started"] <= t <= after["at"]:
            return False
        if previous is not None:
            if key != previous["id"] + 1 or not 0 < t - previous["at"] <= 360:
                return False
        if (row.get("quarantine") is not True or row.get("reservation") != "recovery_required"
                or row.get("fusion") != "ready"
                or row.get("router") != ("ready" if i == 0 else "unavailable")):
            return False
        previous = row
    return (rows[1]["at"] <= before["at"] and after["at"] - rows[-1]["at"] <= 360
            and rows[-1]["at"] - rows[1]["at"] >= INTERVAL_SECONDS - 60)


def review(window, before, after, *, watchdog, budget_seconds, worker_max_age,
           history=None, task_start=None, limit_seconds=None):
    """Use normalized snapshots on the same host clock, supplied in observation order.

    The caller must pass the full ordered watchdog suffix including its ready
    anchor. owner_present=False requires a successful PID enumeration. Probe
    errors other than explicit refusal are inconclusive. The optional time
    window describes correlation only, even when a configured limit falls in it.
    """
    report = diagnose(window, before, after, budget_seconds=budget_seconds,
                      worker_max_age=worker_max_age, history=history)
    report.update(router_gap="inconclusive", limit_in_window=None, cause_proven=False)
    if report["status"] != "persistent_marker_with_inference_deferrals":
        return report
    if len(window["records"]) != window["end"] - window["start"]:
        return report
    if not 1 <= report["observation_span_seconds"] <= 2 * INTERVAL_SECONDS:
        return report
    for sample in (before, after):
        if (type(sample.get("pid")) is not int or not 0 < sample["pid"] < 2**32
                or sample["pid"] != before["pid"]
                or sample.get("owner_present") is not False
                or sample.get("probe") != "ConnectionRefusedError"
                or sample.get("health_http") is not None):
            return report
    if not _transition(watchdog, before, after):
        return report
    last_ok, first_failure = watchdog[0]["at"], watchdog[1]["at"]
    report.update(router_gap="owner_absent_router_refused",
                  unavailable_samples=len(watchdog)-1,
                  transition_window_seconds=first_failure-last_ok)
    if type(limit_seconds) is int and 0 < limit_seconds < 2**40:
        try:
            start = _seconds(task_start)
        except ValueError:
            return report
        if start <= last_ok:
            report["limit_in_window"] = last_ok < start + limit_seconds <= first_failure
    return report
