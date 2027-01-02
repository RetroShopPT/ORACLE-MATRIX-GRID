"""Read-only slot evidence summary for existing supervision, no lock operations.

Input is an already collected, closed UTC slot range [start, end) and metadata
records. A streak measures consecutive unsuccessful observations, not how long
a lock was continuously held, and a practice check is not a model evaluation.
"""
import argparse
import json
from pathlib import Path

INTERVAL_SECONDS = 300
MAX_SLOTS = 2016
MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024
KINDS = ("lock_deferral", "practice_checked", "other_deferral",
         "other_observed", "unknown", "invalid")


def classify(row, slot):
    if row is None:
        return "unknown"
    if row.get("missing") is True or row.get("unreadable") is True:
        return "unknown"
    if (type(row.get("record_slot")) is not int or row["record_slot"] != slot
            or type(row.get("observed_at")) is not int
            or row["observed_at"] // INTERVAL_SECONDS != slot
            or type(row.get("interval_seconds")) is not int
            or row["interval_seconds"] != INTERVAL_SECONDS
            or type(row.get("audit_present")) is not bool
            or row.get("training") is not False or row.get("promoted") is not False):
        return "invalid"
    status, reason = row.get("status"), row.get("reason")
    if status == "deferred":
        if row["audit_present"] or type(reason) is not str or not reason:
            return "invalid"
        return "lock_deferral" if reason == "lock_unavailable" else "other_deferral"
    if status == "practice_checked":
        return "practice_checked" if row["audit_present"] else "invalid"
    if status in ("audited", "no_new_evidence"):
        return "other_observed"
    return "invalid"


def summarize(start, end, records):
    if (type(start) is not int or type(end) is not int
            or start < 0 or not 1 <= end-start <= MAX_SLOTS):
        raise ValueError("invalid closed slot range")
    if type(records) is not list or len(records) > end-start:
        raise ValueError("invalid record collection")
    by_slot = {}
    for row in records:
        if type(row) is not dict:
            raise ValueError("invalid record")
        slot = row.get("slot")
        if type(slot) is not int or not start <= slot < end or slot in by_slot:
            raise ValueError("invalid or duplicate slot")
        by_slot[slot] = row
    counts = dict.fromkeys(KINDS, 0)
    longest = trailing = 0
    last_practice = last_practice_at = None
    for slot in range(start, end):
        row = by_slot.get(slot)
        kind = classify(row, slot)
        counts[kind] += 1
        if kind == "lock_deferral":
            trailing += 1
            longest = max(longest, trailing)
        else:
            trailing = 0
        if kind == "practice_checked":
            last_practice, last_practice_at = slot, row["observed_at"]
    return dict(start=start, end=end, interval_seconds=INTERVAL_SECONDS,
                counts=counts, longest_lock_run=longest,
                trailing_lock_run=trailing,
                trailing_run_first_slot=end-trailing if trailing else None,
                last_practice_slot=last_practice,
                last_practice_observed_at=last_practice_at,
                evidence_complete=not (counts["unknown"] or counts["invalid"]),
                lock_ownership_proven=False, model_evaluation_proven=False)


def _unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("ambiguous snapshot field")
    return result


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def read_snapshot(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot too large")
    doc = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                     parse_constant=_invalid_constant)
    if type(doc) is not dict or set(doc) != {"start", "end", "records"}:
        raise ValueError("invalid snapshot shape")
    return doc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    # Read a caller-supplied snapshot only; no scanning, queue or policy operations.
    try:
        document = read_snapshot(args.snapshot)
        result = summarize(document["start"], document["end"], document["records"])
    except (OSError, ValueError):
        parser.error("invalid or unreadable snapshot")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
