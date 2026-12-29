"""Experimental prepublication qualification for verified append + external pin.

Only for a new receipt from a currently leased, independently recovered
prefix. No recovery shortcut, suffix adoption, repair, clearance or policy
change. Full reference verification and exact stable prefix readback precede
publication; matching disk bytes are checked again after publication. This
opt-in experiment does not replace verified_append_pin.py.
"""
from checkpoint_pins import (_roots, _load_authority, _check_anchor,
                             MAX_PIN_BYTES)
from overlap_journal import verify_journal, MAX_RECEIPTS, MAX_RECEIPT_BYTES
from resume_directory import _read_directory, _stable_read, MANIFEST, MAX_TOTAL
from resumable_overlap import decode, encode, digest
from result_publication.publish_once import publish_json_once


def append_and_capture(snapshot, journal, authority, *, run_sha256,
                       manifest_sha256, previous_receipts, receipt,
                       incremental_summary, anchor=None, guard=lambda: None):
    """Full reference plus exact byte readback; return (summary, pin digest).

    The caller independently obtains incremental_summary from its recovered
    verifier. It is a comparison, never a proof authorising bytes. Neither
    that summary nor a caller-provided digest can bypass reference replay.
    If interrupted after receipt publication, normal recovery rejects the
    unpinned suffix; callers must not retry or remove it automatically.
    """
    if (type(previous_receipts) is not tuple
            or len(previous_receipts) >= MAX_RECEIPTS
            or type(receipt) is not bytes or len(receipt) > MAX_RECEIPT_BYTES):
        raise ValueError("append bounds")
    j, a = _roots(journal, authority)
    count, old_tip, predecessor = _load_authority(
        snapshot, a, run_sha256, manifest_sha256, guard, anchor)
    if count != len(previous_receipts):
        raise ValueError("pin sequence")
    receipts = previous_receipts + (receipt,)
    if any(type(raw) is not bytes or len(raw)>MAX_RECEIPT_BYTES for raw in receipts) or sum(map(len, receipts)) > MAX_TOTAL:
        raise ValueError("append budget")
    tip = digest(receipt)
    summary = verify_journal(snapshot, receipts, tip, guard=guard)
    if summary != incremental_summary:
        raise ValueError("shadow mismatch")
    if decode(receipt)["previous_sha256"] != old_tip:
        raise ValueError("pin predecessor")
    if anchor is not None and digest(receipts[anchor.count-1]) != anchor.tip:
        raise ValueError("aggregate anchor tip")
    # Reject existing suffix/foreign entries before creating the final name.
    # A full exact, stable readback of *all* files follows the publication.
    guard()
    expected = {MANIFEST, *(f"chunk-{i:04}.json" for i in range(1, count+1))}
    found = set()
    for p in j.iterdir():
        guard()
        if p.name not in expected or p.name in found:
            raise ValueError("existing journal mismatch")
        found.add(p.name)
    if found != expected:
        raise ValueError("existing journal mismatch")
    def exact(name, raw):
        if raw != receipts[int(name[6:10])-1]:
            raise ValueError("reference readback mismatch")

    # A name-only preflight cannot detect an already corrupt manifest or
    # same-name receipt. Reject that state without creating an orphan suffix.
    # This is not a replacement for the post-publication readback: a failure
    # after publication must still leave the unpinned suffix for diagnosis.
    _read_directory(snapshot, j, trusted_count=count, trusted_tip=old_tip,
        manifest_sha256=manifest_sha256, visit=exact, guard=guard)
    _check_anchor(j, anchor)
    if _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor) != (count, old_tip, predecessor):
        raise ValueError("authority changed")
    obj = decode(receipt)
    if encode(obj) != receipt:
        raise ValueError("noncanonical receipt")
    path = j / f"chunk-{count+1:04}.json"
    guard()
    result = publish_json_once(path, obj, max_bytes=MAX_RECEIPT_BYTES)
    if result["sha256"] != tip:
        raise ValueError("receipt publication")
    _read_directory(snapshot, j, trusted_count=count+1, trusted_tip=tip,
        manifest_sha256=manifest_sha256, visit=exact, guard=guard)
    _check_anchor(j, anchor)
    if _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor) != (count, old_tip, predecessor):
        raise ValueError("authority changed")
    record = dict(schema=1, run_sha256=run_sha256, manifest_sha256=manifest_sha256,
        source_sha256=snapshot.identity["source_sha256"], count=count+1,
        tip=tip, previous_pin_sha256=predecessor, clearance=False)
    guard()
    pinpath = a / f"pin-{count+1:04}.json"
    result = publish_json_once(pinpath, record, max_bytes=MAX_PIN_BYTES)
    raw, _ = _stable_read(pinpath, MAX_PIN_BYTES)
    if digest(raw) != result["sha256"] or decode(raw) != record:
        raise ValueError("authority readback")
    return summary, result["sha256"]
