"""Experimental, pure reconciliation of a closed-hour recovery receipt.

Inputs are *already verified* hashes, not claims from an untrusted receipt.
This module neither acquires a lease nor reads/writes a history file.
"""
from datetime import datetime, timedelta
from re import fullmatch
from collections.abc import Mapping


class PendingEvidenceError(ValueError):
    """No authoritative pending cursor can be derived from these inputs."""


def _window(hours):
    if not isinstance(hours, (tuple, list)) or not hours:
        raise PendingEvidenceError("empty_or_invalid_window")
    parsed = []
    for hour in hours:
        if type(hour) is not str or not fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}", hour):
            raise PendingEvidenceError("invalid_utc_hour")
        try:
            parsed.append(datetime.strptime(hour, "%Y-%m-%dT%H"))
        except ValueError:
            raise PendingEvidenceError("invalid_utc_hour") from None
    if any(b - a != timedelta(hours=1) for a, b in zip(parsed, parsed[1:])):
        raise PendingEvidenceError("noncontiguous_window")
    return tuple(hours)


def _prefix(window, hashes, label):
    if not isinstance(hashes, Mapping):
        raise PendingEvidenceError(label + "_not_mapping")
    # Keys must be an initial, contiguous prefix, independent of mapping order.
    if len(hashes) > len(window) or set(hashes) != set(window[:len(hashes)]):
        raise PendingEvidenceError(label + "_not_prefix")
    for value in hashes.values():
        if type(value) is not str or not fullmatch(r"[0-9a-f]{64}", value):
            raise PendingEvidenceError(label + "_invalid_sha256")
    return len(hashes)


def remaining_pending_hours(hours, planned_hashes, verified_readbacks, receipt_claims):
    """Return all hours not proved published, or reject inconsistent evidence.

    `hours` is the complete contiguous, previously outstanding UTC window.
    `planned_hashes` is a prefix from a separately validated/pinned write plan
    (empty before plan creation). `verified_readbacks` is a prefix of actual
    destination hashes independently read and validated under the existing
    leases; it may be longer than the receipt after a crash. A receipt can
    never advance past independently confirmed readback. A gap or conflict is
    an error, not permission to overwrite or skip files.
    """
    window = _window(hours)
    p = _prefix(window, planned_hashes, "plan")
    v = _prefix(window, verified_readbacks, "readback")
    c = _prefix(window, receipt_claims, "receipt")
    if v > p or c > v:
        raise PendingEvidenceError("unverified_publication")
    if any(verified_readbacks[h] != planned_hashes[h] for h in window[:v]):
        raise PendingEvidenceError("readback_plan_mismatch")
    if any(receipt_claims[h] != verified_readbacks[h] for h in window[:c]):
        raise PendingEvidenceError("receipt_readback_mismatch")
    return list(window[v:])
