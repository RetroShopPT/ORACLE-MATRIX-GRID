"""Experimental read-only bridge between frozen-plan replay and pending cursor.

Caller must hold the existing leases and provide independent pins. This does
not write, acquire locks, recover unknown plans, or grant production authority.
Only a complete dependency prefix can advance the pending UTC window.
"""
from pathlib import Path
from hourly_batch_replay import (
    Conflict, LIMIT, _check_guard, _digest_check, _directory, _entries,
    _parse, _prior, _read, _sha, _stamp,
)
from hourly_pending_prefix import remaining_pending_hours
from publish_once import encode


def inspect_batch_prefix(root, plan_path, hours, *, expected_plan_sha256,
                         expected_prior_sha256, receipt_claims, guard=None):
    """Independently verify present artifacts and derive outstanding hours.

    All existing feedback/audit/hour files must be an exact contiguous prefix
    of the pinned plan. Hours may extend beyond the plan, but the plan itself
    must begin with the oldest pending hour. An absent suffix is not published.
    Stop on an absent prerequisite, mismatched data, or changing evidence.
    No publication proceeds, even on a complete prefix.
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
    if len({p for p, _ in entries}) != len(entries) or path in {p for p, _ in entries}:
        raise Conflict("destination_alias")
    expected = [(p, encode(obj)) for p, obj in entries]
    planned = {p.stem: _sha(wanted) for p, wanted in expected[2:]}
    # Validate that the plan covers the oldest pending prefix, not a new
    # tail or an arbitrary window. Receipt claims are checked after readback.
    remaining_pending_hours(hours, planned, {}, {})
    observed = []
    missing = False
    readbacks = {}
    for i, (p, wanted) in enumerate(expected):
        _check_guard(guard)
        have = _read(p, LIMIT)
        if have is None:
            missing = True
        elif have != wanted:
            raise Conflict("artifact_conflict")
        elif missing:
            raise Conflict("noncontiguous_prefix")
        elif i >= 2:
            readbacks[p.stem] = _sha(have)
        observed.append(have)
    # Verify both the existing prefix and absent suffix again, before
    # returning an authoritative cursor under the caller's existing lease.
    for (p, _), have in zip(expected, observed):
        _check_guard(guard)
        if _read(p, LIMIT) != have:
            raise Conflict("prefix_changed")
    _check_guard(guard)
    if _read(path, LIMIT) != raw:
        raise Conflict("plan_changed")
    _prior(comparison, _stamp(plan["hours"][0]["period_start_utc"]), expected_prior_sha256)
    _check_guard(guard)
    return {
        "planned_hashes": planned,
        "verified_readbacks": readbacks,
        "pending_hours": remaining_pending_hours(hours, planned, readbacks, receipt_claims),
        "prefix_artifacts": sum(v is not None for v in observed),
        "read_only": True,
    }
