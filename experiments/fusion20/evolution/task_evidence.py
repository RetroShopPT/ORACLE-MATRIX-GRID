"""Offline scheduler evidence for a router gap. No permissions or side effects."""
import re

from inference_gap import _seconds
from router_gap import review

_GUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_UNKNOWN = ("unknown", "unknown")
_LAUNCH = {110: "on_demand", 119: "logon"}
_REASON = {329: "timeout_event", 330: "request_event", 202: "action_failure_event"}
_CODES = {100, 111, 331} | _LAUNCH.keys() | _REASON.keys()


def _interpret(events, start, limit, last_ok, first_down):
    # Closed, deliberately narrow vocabulary. Do not silently drop conflicts.
    if type(events) is not list or not 1 <= len(events) <= len(_CODES):
        return _UNKNOWN
    seen = {}
    instance = None
    previous = 0
    for item in events:
        if type(item) is not dict or item.keys() != {"at", "code", "instance"}:
            return _UNKNOWN
        code, key = item["code"], item["instance"]
        if (type(code) is not int or code not in _CODES or code in seen
                or type(key) is not str or not _GUID.fullmatch(key)
                or key == "00000000-0000-0000-0000-000000000000"
                or instance is not None and key != instance):
            return _UNKNOWN
        instance = key
        try:
            t = _seconds(item["at"])
        except ValueError:
            return _UNKNOWN
        if t < previous or t > first_down:
            return _UNKNOWN
        previous = t
        if code in _LAUNCH:
            if "launch" in seen or 100 in seen or not start-2 <= t < start+1:
                return _UNKNOWN
            seen["launch"] = _LAUNCH[code]
        elif code == 100:
            if not start <= t < start+1 or t > last_ok:
                return _UNKNOWN
        elif 100 not in seen:
            return _UNKNOWN
        elif code == 331:
            if t > last_ok:
                return _UNKNOWN
        elif t <= last_ok:
            return _UNKNOWN
        seen[code] = t
    if 100 not in seen:
        return _UNKNOWN
    launch = seen.get("launch", "unknown")
    reasons = _REASON.keys() & seen.keys()
    if len(reasons) > 1:
        return _UNKNOWN
    if 329 in seen and (launch == "on_demand" or 331 in seen
                        or not last_ok < seen[100] + limit <= seen[329]):
        return _UNKNOWN
    if reasons:
        return launch, _REASON[reasons.pop()]
    if 111 in seen:
        return launch, "unspecified"
    return launch, "timer_setup_failed" if 331 in seen else "unknown"


def review_task(window, before, after, *, watchdog, events, task_start,
                limit_seconds, **options):
    """Attach hints, never a causal or recovery decision.

    Trusted caller supplies normalized events for one task, one host and one
    instance, in record order, with the UTC start truncated to whole seconds.
    Unavailable log -> None. Never pass raw event payloads or account names.
    """
    report = review(window, before, after, watchdog=watchdog, task_start=task_start,
                    limit_seconds=limit_seconds, **options)
    launch, hint = _UNKNOWN
    if (report["router_gap"] == "owner_absent_router_refused"
            and report["limit_in_window"] is not None and type(task_start) is int):
        launch, hint = _interpret(events, task_start, limit_seconds,
                                  watchdog[0]["at"], watchdog[1]["at"])
    report.update(launch=launch, task_evidence=hint)
    return report
