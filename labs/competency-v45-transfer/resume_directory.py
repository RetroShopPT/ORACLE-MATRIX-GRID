"""Read-only, bounded restart qualification for an existing overlap journal.

The count, tip and manifest digest MUST come from independently persisted
readback evidence, never from the directory being qualified. Call under the
existing leases with the same pinned snapshot. No repair, deletion, writing,
training, clearance or lock acquisition; an unpinned suffix blocks continuation.
"""
from pathlib import Path
from dataclasses import dataclass, field
import os
import stat

from resumable_overlap import decode, digest, _sha
from overlap_journal import MAX_RECEIPTS, MAX_RECEIPT_BYTES
from incremental_journal import IncrementalJournal

MANIFEST = "source-manifest-private.json"
MAX_TOTAL = 32 * 1024 * 1024


def _identity(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _same_open_file(path_stat, handle_stat, *, windows):
    # Windows path and open-handle stat can report different ctime values
    # for the same unchanged NTFS file. Compare the shared identity fields
    # across views, but retain full ctime checks within each view.
    path_id, handle_id = _identity(path_stat), _identity(handle_stat)
    return path_id[:4] == handle_id[:4] if windows else path_id == handle_id


def _checked(path, directory=False):
    st = path.lstat()
    is_kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not is_kind(st.st_mode) or getattr(st, "st_file_attributes", 0) & 1024:
        raise ValueError("unexpected file type")
    return st


def _stable_read(path, budget):
    before = _checked(path)
    if before.st_size > budget:
        raise ValueError("receipt budget")
    with path.open("rb") as f:
        handle_before = os.fstat(f.fileno())
        if not _same_open_file(before, handle_before, windows=os.name == "nt"):
            raise ValueError("file changed")
        raw = f.read(budget + 1)
        if _identity(os.fstat(f.fileno())) != _identity(handle_before):
            raise ValueError("file changed")
    if len(raw) != before.st_size or _identity(_checked(path)) != _identity(before):
        raise ValueError("file changed")
    return raw, _identity(before)


@dataclass(frozen=True)
class ResumePrefix:
    previous: bytes | None
    tip: str | None
    next_name: str | None
    verifier: IncrementalJournal
    _confirmed: tuple = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        # The verifier is intentionally mutable for a shadow append. The
        # prefix's tip, previous receipt and next name remain committed
        # until publication. Keep the matching summary detached as well;
        # use verifier.summary() explicitly for provisional progress.
        object.__setattr__(self, "_confirmed", tuple(self.verifier.summary().items()))

    def summary(self):
        """Return the confirmed prefix, not any uncommitted verifier state."""
        return dict(self._confirmed)


def _read_directory(snapshot, directory, *, trusted_count, trusted_tip,
                    manifest_sha256, visit, guard):
    """Common bounded inventory/readback; caller owns structural checks."""
    if (type(trusted_count) is not int or not 0 <= trusted_count <= MAX_RECEIPTS
            or not _sha(manifest_sha256)
            or (trusted_count == 0 and trusted_tip is not None)
            or (trusted_count > 0 and not _sha(trusted_tip))):
        raise ValueError("independent pins")
    root = Path(directory).absolute()
    for path in (root, *root.parents):
        _checked(path, directory=True)
    before = _identity(_checked(root, directory=True))
    expected = [MANIFEST] + [f"chunk-{i:04}.json" for i in range(1, trusted_count + 1)]
    wanted = set(expected)
    def inventory():
        found = set()
        with os.scandir(root) as files:
            for entry in files:
                guard()
                if entry.name not in wanted or entry.name in found:
                    raise ValueError("untrusted suffix or unexpected entry")
                found.add(entry.name)
        if found != wanted:
            raise ValueError("missing receipt or manifest")
    inventory()
    manifest, identity = _stable_read(root / MANIFEST, MAX_RECEIPT_BYTES)
    if digest(manifest) != manifest_sha256:
        raise ValueError("manifest pin")
    m = decode(manifest)
    scope = {"source_id": "source_id", "sha256": "source_sha256",
             "bytes": "source_bytes", "engine_sha256": "engine_sha256",
             "candidate_sha256": "candidate_sha256", "line_count": "line_count"}
    if (type(m) is not dict or m.get("clearance") is not False
            or any(type(m.get(k)) is not type(snapshot.identity[v])
                   or m.get(k) != snapshot.identity[v] for k, v in scope.items())):
        raise ValueError("manifest scope")
    identities = {MANIFEST: identity}
    total = len(manifest)
    previous = None
    for name in expected[1:]:
        guard()
        raw, identity = _stable_read(root / name, min(MAX_RECEIPT_BYTES, MAX_TOTAL-total))
        total += len(raw)
        identities[name] = identity
        visit(name, raw)
        previous = raw
    if (digest(previous) if previous is not None else None) != trusted_tip:
        raise ValueError("journal tip")
    inventory()
    for name, old in identities.items():
        guard()
        if _identity(_checked(root / name)) != old:
            raise ValueError("file changed")
    if _identity(_checked(root, directory=True)) != before:
        raise ValueError("directory changed")
    guard()
    return previous


def qualify_directory(snapshot, directory, *, trusted_count, trusted_tip,
                      manifest_sha256, guard=lambda: None):
    """Return a verified resume prefix, or fail closed without modifying files.

    A complete source has next_name=None. An empty pinned journal has
    previous=None, tip=None, and starts at chunk-0001.json. A directory with
    any missing, extra or unrecognised entry is blocked, even if a shorter
    independently pinned prefix would otherwise be valid.
    """
    verifier = IncrementalJournal(snapshot)
    previous = _read_directory(snapshot, directory, trusted_count=trusted_count,
        trusted_tip=trusted_tip, manifest_sha256=manifest_sha256,
        visit=lambda _, raw: verifier.append(raw, digest(raw), guard=guard),
        guard=guard)
    if verifier.tip != trusted_tip:
        raise ValueError("journal tip")
    next_name = None if verifier.summary()["complete"] else f"chunk-{trusted_count+1:04}.json"
    if next_name is not None and trusted_count >= MAX_RECEIPTS:
        raise ValueError("journal receipt limit")
    return ResumePrefix(previous, trusted_tip, next_name, verifier)
