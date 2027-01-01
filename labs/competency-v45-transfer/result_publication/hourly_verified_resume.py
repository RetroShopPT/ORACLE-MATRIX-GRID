"""Experimental, one existing lease, one pinned plan, no new scheduler."""
from pathlib import Path

from hourly_batch_replay import Conflict, _check_guard, _directory, resume_batch
from hourly_prefix_readback import inspect_batch_prefix


def _check_tail(root, tail, guard):
    # A dangling link, directory or unreadable destination cannot prove absence.
    directory = _directory(Path(root) / "hourly-comparison")
    for hour in tail:
        _check_guard(guard)
        try:
            (directory / (hour + ".json")).lstat()
        except FileNotFoundError:
            continue
        raise Conflict("unplanned_hour_present")
    _check_guard(guard)


def verified_resume(root, plan_path, hours, *, expected_plan_sha256,
                    expected_prior_sha256, receipt_claims, guard):
    """Check all pending hours before writing. Caller owns both existing leases.

    Only for a trusted local directory with cooperative writers. The immutable
    plan and prior checkpoint must be pinned independently. Never infer a
    missing plan from existing files. An error after a write requires replay
    with the same pins, window and lease policy. Never remove a partial prefix.
    """
    if not callable(guard) or type(hours) not in (tuple, list):
        raise ValueError("guard and pending window required")
    window = tuple(hours)
    pins = dict(expected_plan_sha256=expected_plan_sha256,
                expected_prior_sha256=expected_prior_sha256, guard=guard)
    before = inspect_batch_prefix(root, plan_path, window,
                                  receipt_claims=receipt_claims, **pins)
    planned = before["planned_hashes"]
    tail = window[len(planned):]
    _check_tail(root, tail, guard)
    replay = resume_batch(root, plan_path, **pins)
    if (replay["prefix_adopted"] != before["prefix_artifacts"]
            or replay["hour_sha256"] != list(planned.values())):
        raise Conflict("prefix_drift")
    after = inspect_batch_prefix(root, plan_path, window,
                                 receipt_claims=planned, **pins)
    if after["verified_readbacks"] != planned or after["pending_hours"] != list(tail):
        raise Conflict("incomplete_publication")
    _check_tail(root, tail, guard)
    return dict(replay=replay, pending_hours=list(tail), published_hashes=planned)
