"""Experimental replay of an already frozen multi-hour publication plan.

Requires a caller-owned existing lease, a trusted local directory, a separately
trusted plan digest and prior checkpoint digest. No reading live report inputs,
scheduler, new lock, overwrite, merge, or model operations. Process-crash
recovery only; not a multi-file transaction or power-loss durability guarantee.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path
import re

from hourly_bundle import Conflict, _directory, _read, _publish_or_adopt
from publish_once import encode

LIMIT = 16 * 1024 * 1024
MAX_HOURS = 24
_SHA = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\.json")
UTC = dt.timezone.utc
ONE = dt.timedelta(hours=1)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _digest(obj):
    return _sha(encode(obj))


def _digest_check(value):
    if type(value) is not str or _SHA.fullmatch(value) is None:
        raise Conflict("invalid_digest")


def _parse(raw):
    try:
        obj = json.loads(raw.decode("utf-8"))
        if type(obj) is not dict or encode(obj) != raw:
            raise ValueError
        return obj
    except (ValueError, UnicodeError, RecursionError, OverflowError):
        raise Conflict("noncanonical_object") from None


def _stamp(value):
    try:
        if type(value) is not str:
            raise ValueError
        t = dt.datetime.fromisoformat(value)
        if t.utcoffset() != dt.timedelta(0) or t.minute or t.second or t.microsecond:
            raise ValueError
        return t.astimezone(UTC)
    except (ValueError, TypeError, OverflowError):
        raise Conflict("invalid_period") from None


def _name(value, prefix):
    if type(value) is not str or not _NAME.fullmatch(value) or not value.startswith(prefix):
        raise Conflict("invalid_artifact_name")
    return value


def _check_guard(guard):
    if guard is not None:
        try:
            guard()
        except Exception:
            raise Conflict("guard_stopped") from None


def _prior(root, first, expected):
    try:
        start = first - ONE
    except OverflowError:
        raise Conflict("invalid_period") from None
    path = root / (start.strftime("%Y-%m-%dT%H") + ".json")
    raw = _read(path, LIMIT)
    if raw is None or _sha(raw) != expected:
        raise Conflict("prior_checkpoint_mismatch")
    obj = _parse(raw)
    if (_stamp(obj.get("period_start_utc")) != start
            or _stamp(obj.get("period_end_utc")) != first
            or type(obj.get("windows")) is not dict):
        raise Conflict("prior_checkpoint_scope")
    return obj


def _entries(plan, root, comparison, prior_sha):
    if set(plan) != {"audit", "feedback", "hours"}:
        raise Conflict("invalid_plan_schema")
    audit, fb, hours = plan["audit"], plan["feedback"], plan["hours"]
    if (type(audit) is not dict or type(fb) is not dict or type(hours) is not list
            or not 1 <= len(hours) <= MAX_HOURS or any(type(h) is not dict for h in hours)):
        raise Conflict("invalid_plan_schema")
    if audit.get("hourly_source_validated") is not True:
        raise Conflict("unvalidated_source")
    coverage = audit.get("closed_hours")
    if type(coverage) is not list or len(coverage) != len(hours):
        raise Conflict("invalid_audit_coverage")
    link = audit.get("oracle_feedback")
    if type(link) is not dict or link.get("sha256") != _digest(fb):
        raise Conflict("feedback_hash_chain")
    name_f = _name(link.get("file"), "feedback-supervision-")
    name_a = _name(hours[0].get("source_audit"), "audit-supervision-")
    audit_sha = _digest(audit)
    start = _stamp(hours[0].get("period_start_utc"))
    prev = _prior(comparison, start, prior_sha)
    prev_windows = prev["windows"]
    entries = [(root / name_f, fb), (root / name_a, audit)]
    for i, (h, c) in enumerate(zip(hours, coverage)):
        try:
            t = start + i * ONE
            end = t + ONE
        except OverflowError:
            raise Conflict("invalid_period") from None
        if _stamp(h.get("period_start_utc")) != t or _stamp(h.get("period_end_utc")) != end:
            raise Conflict("noncontiguous_hours")
        if (h.get("source_audit") != name_a or h.get("source_audit_sha256") != audit_sha
                or h.get("prior_hour_sha256") != prior_sha
                or type(h.get("windows")) is not dict
                or encode(h.get("prior_hour_windows")) != encode(prev_windows)):
            raise Conflict("hour_hash_chain")
        if (type(c) is not dict or _stamp(c.get("hour")) != t
                or encode(c.get("windows")) != encode(h["windows"])):
            raise Conflict("audit_hour_mismatch")
        entries.append((comparison / (t.strftime("%Y-%m-%dT%H") + ".json"), h))
        prior_sha = _digest(h)
        prev_windows = h["windows"]
    return entries


def resume_batch(root, plan_path, *, expected_plan_sha256, expected_prior_sha256, guard=None):
    """Adopt only an exact contiguous prefix; write missing suffix once.

    Validate all existing destinations *before* a write. Gaps or conflicting
    bytes refuse the whole operation, even if a later artifact matches.
    Caller obtains pins from independent durable records, NOT from the
    untrusted plan itself. Current callback cannot preempt synchronous I/O.
    No publication plan is rebuilt; no report directories are read.
    """
    _digest_check(expected_plan_sha256)
    _digest_check(expected_prior_sha256)
    if guard is not None and not callable(guard):
        raise ValueError("callable guard required")
    _check_guard(guard)
    root = _directory(Path(root))
    comparison = _directory(root / "hourly-comparison")
    path = Path(plan_path)
    _directory(path.parent)
    raw = _read(path, LIMIT)
    if raw is None or _sha(raw) != expected_plan_sha256:
        raise Conflict("plan_pin_mismatch")
    plan = _parse(raw)
    entries = _entries(plan, root, comparison, expected_prior_sha256)
    expected = [(p, encode(obj)) for p, obj in entries]
    if len({p for p, _ in expected}) != len(expected) or path in {p for p, _ in expected}:
        raise Conflict("destination_alias")
    prefix = 0
    gap = False
    for p, wanted in expected:
        _check_guard(guard)
        have = _read(p, LIMIT)
        if have is None:
            gap = True
        elif have != wanted:
            raise Conflict("artifact_conflict")
        elif gap:
            raise Conflict("noncontiguous_prefix")
        else:
            prefix += 1
    # Revalidate the independent plan pin after the preflight. Existing lease
    # protects cooperative writers; this is not a hostile-writer sandbox.
    _check_guard(guard)
    if _read(path, LIMIT) != raw:
        raise Conflict("plan_changed")
    _prior(comparison, _stamp(plan["hours"][0]["period_start_utc"]), expected_prior_sha256)
    states = []
    for i, (p, obj) in enumerate(entries):
        _check_guard(guard)
        if i < prefix:
            if _read(p, LIMIT) != expected[i][1]:
                raise Conflict("prefix_changed")
            state = "adopted"
        else:
            state = _publish_or_adopt(p, obj, LIMIT)
        states.append(state)
    _check_guard(guard)
    # Verify all actual bytes and the plan/pin before declaring completion.
    for p, wanted in expected:
        _check_guard(guard)
        if _read(p, LIMIT) != wanted:
            raise Conflict("readback")
    if _read(path, LIMIT) != raw:
        raise Conflict("plan_changed")
    _prior(comparison, _stamp(plan["hours"][0]["period_start_utc"]), expected_prior_sha256)
    _check_guard(guard)
    return {"plan_sha256": expected_plan_sha256, "hours": len(plan["hours"]),
            "prefix_adopted": prefix, "states": states,
            "hour_sha256": [_sha(x[1]) for x in expected[2:]],
            "verified": True}
