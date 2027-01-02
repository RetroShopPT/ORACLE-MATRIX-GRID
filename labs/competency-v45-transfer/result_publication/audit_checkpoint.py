"""Experimental, pure verification of a serialized progress envelope.

Validate the assembled object, not a local variable holding earlier data.
Expected receipt hashes and tip must be read independently by the caller.
No filesystem, scheduler or lease operations.
"""
from re import fullmatch

class CheckpointEvidenceError(ValueError):
    """The assembled audit cannot demonstrate progress."""

def is_digest(value):
    return type(value) is str and fullmatch(r"[a-f0-9]{64}",value) is not None

def validate_experiment(audit, *, expected_completed, expected_total, block_size,
                        verified_receipts, verified_tip):
    """Return a compact independently checked checkpoint, or reject.

    Caller owns the validated immutable receipt sequence and its last tip.
    The terminal total may be reached with a final partial block.
    No recovery or writes performed. Booleans are not integer counters.
    """
    if any(type(n) is not int for n in (expected_completed, expected_total, block_size)):
        raise CheckpointEvidenceError("invalid_reference_counter")
    if not 0 <= expected_completed <= expected_total or expected_total < 1 or block_size < 1:
        raise CheckpointEvidenceError("invalid_reference_range")
    if expected_completed != expected_total and expected_completed % block_size:
        raise CheckpointEvidenceError("invalid_partial_block")
    if type(verified_receipts) not in (tuple,list) or any(not is_digest(h) for h in verified_receipts):
        raise CheckpointEvidenceError("invalid_reference_receipts")
    want = tuple(verified_receipts)
    if len(want) != (expected_completed+block_size-1)//block_size or len(set(want)) != len(want):
        raise CheckpointEvidenceError("invalid_reference_count")
    if not is_digest(verified_tip):
        raise CheckpointEvidenceError("invalid_reference_tip")
    if type(audit) is not dict or type(audit.get("schema")) is not int or audit["schema"] != 1:
        raise CheckpointEvidenceError("invalid_envelope")
    exp = audit.get("experiment")
    if type(exp) is not dict:
        raise CheckpointEvidenceError("experiment_not_object")
    n = exp.get("completed")
    if type(n) is not int or n != expected_completed:
        raise CheckpointEvidenceError("completed_mismatch")
    received = exp.get("ordered_receipt_sha256")
    if type(received) is not list or any(not is_digest(h) for h in received) or tuple(received) != want:
        raise CheckpointEvidenceError("receipt_sequence_mismatch")
    tip = exp.get("tip")
    if not is_digest(tip) or tip != verified_tip:
        raise CheckpointEvidenceError("tip_mismatch")
    return dict(completed=n, total=expected_total, receipt_count=len(want), tip=tip)
