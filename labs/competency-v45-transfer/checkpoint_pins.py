"""Experimental, per-checkpoint external readback evidence.

The caller supplies a trusted, separate evidence directory, a run identity
and manifest digest established outside the journal. Both existing leases
remain mandatory for the real scanner. This is not a security boundary
against writers who can modify the authority directory; it is an
append-only, process-interruption protocol for cooperative local writers.
No repair, overwrite, clearance, or adoption of unpinned journal data.
"""
from pathlib import Path
from dataclasses import dataclass
import re
import os

from resumable_overlap import decode, digest, _sha
from overlap_journal import MAX_RECEIPTS
from resume_directory import qualify_directory, _checked, _stable_read, _identity
from result_publication.publish_once import publish_json_once

MAX_PIN_BYTES = 4096
PIN_NAME = re.compile(r"pin-(\d{4})\.json")
PENDING_NAME = re.compile(r"\.result-[A-Za-z0-9_-]+\.pending")
FIELDS = {"schema", "run_sha256", "manifest_sha256", "source_sha256",
          "count", "tip", "previous_pin_sha256", "clearance"}

@dataclass(frozen=True)
class AggregateAnchor:
    """Independent, externally verified aggregate receipt; never derive from journal.

    The caller validates the original receipt bytes against receipt_sha256
    and extracts its manifest-bound count/tip before calling this module.
    """
    count: int
    tip: str
    receipt_sha256: str

    def __post_init__(self):
        if (type(self.count) is not int or not 1 <= self.count <= MAX_RECEIPTS
                or not _sha(self.tip) or not _sha(self.receipt_sha256)):
            raise ValueError("aggregate anchor")


@dataclass(frozen=True)
class ObservedHead:
    """Last head authorised by a verified outer receipt, not disk discovery.

    A supervisor must supply this triple from its independent readback
    evidence. The marker is the latest pin SHA, or the aggregate receipt
    SHA if no suffix was committed. A locally valid but unobserved suffix
    is deliberately not admissible for this stricter restart contract.
    """
    count: int
    tip: str | None
    marker: str | None

    def __post_init__(self):
        if (type(self.count) is not int or not 0 <= self.count <= MAX_RECEIPTS
                or (self.count == 0 and (self.tip is not None or self.marker is not None))
                or (self.count > 0 and (not _sha(self.tip) or not _sha(self.marker)))):
            raise ValueError("observed head")

    def triple(self):
        return self.count, self.tip, self.marker


def _base(anchor):
    if anchor is None:
        return 0, None, None
    if type(anchor) is not AggregateAnchor:
        raise ValueError("aggregate anchor")
    return anchor.count, anchor.tip, anchor.receipt_sha256


def _check_anchor(journal, anchor):
    # The final chain must still contain the independently authorised prefix.
    if anchor is not None:
        from overlap_journal import MAX_RECEIPT_BYTES
        raw, _ = _stable_read(journal / f"chunk-{anchor.count:04}.json", MAX_RECEIPT_BYTES)
        if digest(raw) != anchor.tip:
            raise ValueError("aggregate anchor tip")


def _roots(journal, authority):
    j, a = Path(journal).absolute(), Path(authority).absolute()
    for root in (j, a):
        for p in (root, *root.parents):
            _checked(p, directory=True)
    # Such paths must not alias each other or be nested. Resolve normal
    # lexical aliases after rejecting symlinks/reparse points.
    j, a = j.resolve(strict=True), a.resolve(strict=True)
    if j == a or j in a.parents or a in j.parents:
        raise ValueError("authority not separate")
    return j, a


def _inventory(authority, guard, base=0):
    pins = {}
    pending = 0
    with os.scandir(authority) as entries:
        for entry in entries:
            guard()
            m = PIN_NAME.fullmatch(entry.name)
            if m:
                count = int(m.group(1))
                if not base < count <= MAX_RECEIPTS or count in pins:
                    raise ValueError("authority sequence")
                pins[count] = entry.name
            elif PENDING_NAME.fullmatch(entry.name):
                # publish_once's abandoned temporary names are not pins.
                # Never remove or read their contents; bound their number.
                pending += 1
                if pending > 32:
                    raise ValueError("pending budget")
                _checked(authority / entry.name)
            else:
                raise ValueError("unexpected authority entry")
    if set(pins) != set(range(base+1, base+len(pins)+1)):
        raise ValueError("authority gap")
    return pins


def _load_authority(snapshot, authority, run_sha256, manifest_sha256, guard, anchor=None):
    if not _sha(run_sha256) or not _sha(manifest_sha256):
        raise ValueError("external plan pins")
    root_before = _identity(_checked(authority, directory=True))
    base, tip, previous = _base(anchor)
    names = _inventory(authority, guard, base)
    ids = {}
    for count in range(base+1, base+len(names)+1):
        guard()
        raw, ident = _stable_read(authority / names[count], MAX_PIN_BYTES)
        ids[names[count]] = ident
        p = decode(raw)
        if (type(p) is not dict or set(p) != FIELDS
                or type(p["schema"]) is not int or p["schema"] != 1
                or type(p["count"]) is not int or p["count"] != count
                or p["run_sha256"] != run_sha256
                or p["manifest_sha256"] != manifest_sha256
                or p["source_sha256"] != snapshot.identity["source_sha256"]
                or p["previous_pin_sha256"] != previous
                or p["clearance"] is not False or not _sha(p["tip"])):
            raise ValueError("authority record")
        previous, tip = digest(raw), p["tip"]
    if _inventory(authority, guard, base) != names:
        raise ValueError("authority changed")
    for name, old in ids.items():
        guard()
        if _identity(_checked(authority / name)) != old:
            raise ValueError("authority changed")
    if _identity(_checked(authority, directory=True)) != root_before:
        raise ValueError("authority changed")
    guard()
    return base+len(names), tip, previous


def capture_pin(snapshot, journal, authority, *, run_sha256, manifest_sha256,
                verified_count, verified_tip, anchor=None, guard=lambda: None):
    """Persist an independently validated tip after the journal readback.

    Must be called by the authorized scan process before another chunk. The
    supplied tip comes from verification in that process, not from disk
    discovery at restart. Re-qualifies the exact directory to bind the pin.
    A failure leaves the existing journal and old pins intact.
    """
    if type(verified_count) is not int or not 1 <= verified_count <= MAX_RECEIPTS or not _sha(verified_tip):
        raise ValueError("verified count/tip")
    j, a = _roots(journal, authority)
    count, old_tip, previous = _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor)
    if verified_count != count+1:
        raise ValueError("pin sequence")
    prefix = qualify_directory(snapshot, j, trusted_count=verified_count,
        trusted_tip=verified_tip, manifest_sha256=manifest_sha256, guard=guard)
    _check_anchor(j, anchor)
    if decode(prefix.previous)["previous_sha256"] != old_tip:
        raise ValueError("pin predecessor")
    if _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor) != (count, old_tip, previous):
        raise ValueError("authority changed")
    record = dict(schema=1, run_sha256=run_sha256, manifest_sha256=manifest_sha256,
        source_sha256=snapshot.identity["source_sha256"], count=verified_count,
        tip=verified_tip, previous_pin_sha256=previous, clearance=False)
    guard()
    path = a / f"pin-{verified_count:04}.json"
    result = publish_json_once(path, record, max_bytes=MAX_PIN_BYTES)
    raw, _ = _stable_read(path, MAX_PIN_BYTES)
    if digest(raw) != result["sha256"] or decode(raw) != record:
        raise ValueError("authority readback")
    return result["sha256"]


def recover_pinned(snapshot, journal, authority, *, run_sha256,
                   manifest_sha256, anchor=None, guard=lambda: None):
    """Replay only externally committed pins. An unpinned suffix blocks."""
    return _recover(snapshot, journal, authority, run_sha256, manifest_sha256,
                    anchor, guard, observed_head=None)


def recover_observed_pinned(snapshot, journal, authority, *, run_sha256,
                            manifest_sha256, observed_head, anchor=None,
                            guard=lambda: None):
    """Require the independently observed head, before replaying the journal.

    The caller must verify the outer receipt and hold the existing leases.
    This checks equality, not provenance of caller input; it never repairs,
    adopts, authorises, writes or removes any evidence.
    """
    if type(observed_head) is not ObservedHead:
        raise ValueError("observed head required")
    return _recover(snapshot, journal, authority, run_sha256, manifest_sha256,
                    anchor, guard, observed_head=observed_head)


def _recover(snapshot, journal, authority, run_sha256, manifest_sha256,
             anchor, guard, observed_head):
    j, a = _roots(journal, authority)
    count, tip, marker = _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor)
    if observed_head is not None and (count, tip, marker) != observed_head.triple():
        raise ValueError("observed authority head mismatch")
    prefix = qualify_directory(snapshot, j, trusted_count=count, trusted_tip=tip,
        manifest_sha256=manifest_sha256, guard=guard)
    _check_anchor(j, anchor)
    # Recheck external evidence after journal validation under the same lease.
    if _load_authority(snapshot, a, run_sha256, manifest_sha256, guard, anchor) != (count, tip, marker):
        raise ValueError("authority changed")
    return prefix
