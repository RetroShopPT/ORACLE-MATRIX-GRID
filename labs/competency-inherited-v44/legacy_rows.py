"""Read-only reconciliation of a bounded, normalized legacy M68K stream."""
import hashlib
import json

from carry_sources import checked_snapshot
from legacy_carry_projection import projection as carry
from legacy_field_projection import projection as field
from legacy_merge_projection import projection as merge

PROJECTORS = {"carry": carry, "field": field, "merge": merge}
COLUMNS = {"domain", "family", "prompt", "answer"}
MAX_BYTES = 8 * 1024 * 1024


def _unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("duplicate column")
    return row


def _key(line):
    if not line or len(line) > 1024 or b"\r" in line:
        return None
    try:
        row = json.loads(line.decode("ascii"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        return None
    if (type(row) is not dict or row.keys() != COLUMNS
            or any(type(v) is not str for v in row.values())):
        return None
    project = PROJECTORS.get(row["family"])
    return project(row) if project else None


def checked_legacy_snapshot(raw, streams, pins, expected):
    """Check a nonempty ASCII JSONL export with LF and an optional final LF.

    Require independently held digest and projection pins. Never log the
    returned snapshot. Other origins receive projection checks only.
    No provenance, clearance, training or eligibility decisions.
    """
    _check_export(raw, expected)
    snapshot = checked_snapshot(streams, pins)
    _match_rows(raw, snapshot["legacy"])
    return snapshot


def checked_joint_snapshot(packs, digests, raw, expected, streams, pins):
    """Reconcile both practice packs and legacy rows against one pinned copy.

    All inputs and independently held pins must be stable for this call.
    No source keys leave the caller. The other three origins have only
    projection checks. No change to admission or training.
    """
    from practice_rows import checked_practice_snapshot

    _check_export(raw, expected)
    snapshot = checked_practice_snapshot(packs, streams, pins, digests)
    _match_rows(raw, snapshot["legacy"])
    return snapshot


def _check_export(raw, expected):
    if (type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES
            or type(expected) is not str or hashlib.sha256(raw).hexdigest() != expected):
        raise ValueError("invalid legacy input or digest")


def _match_rows(raw, keys):
    count = raw.count(b"\n") + int(not raw.endswith(b"\n"))
    if count != len(keys):
        raise ValueError("legacy row count mismatch")
    for n, (line, key) in enumerate(zip(raw.removesuffix(b"\n").split(b"\n"),
                                        keys, strict=True), 1):
        actual = _key(line)
        if actual is None:
            raise ValueError(f"invalid legacy row or answer at line {n}")
        if actual != key:
            raise ValueError(f"legacy projection mismatch at line {n}")
