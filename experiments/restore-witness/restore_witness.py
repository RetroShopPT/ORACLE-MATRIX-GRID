"""Small, offline, data-only restore rehearsal; never a production restorer."""
from contextlib import contextmanager
import gzip
import hashlib
import io
from pathlib import Path
import re
import tarfile
import tempfile

LIMIT = 8 * 1024 * 1024
MAX_FILES = 256
PART = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,63}")
HEX = re.compile(r"[0-9a-f]{64}")
RESERVED = {"CON", "PRN", "AUX", "NUL",
            *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def portable(name):
    if type(name) is not str or len(name) > 180:
        raise ValueError("invalid name")
    parts = name.split("/")
    if any(not PART.fullmatch(p) or p.endswith(".") or
           p.split(".")[0].upper() in RESERVED for p in parts):
        raise ValueError("nonportable name")
    return parts

def verified_archive(path, archive_sha):
    if type(archive_sha) is not str or not HEX.fullmatch(archive_sha):
        raise ValueError("invalid archive digest")
    with Path(path).open("rb") as f:
        data = f.read(LIMIT+1)
    if len(data) > LIMIT or sha(data) != archive_sha:
        raise ValueError("archive size or digest")
    return data

def manifest_check(manifest):
    if type(manifest) is not dict or not 1 <= len(manifest) <= MAX_FILES:
        raise ValueError("manifest cardinality")
    files, dirs = {}, {}
    total = 0
    for name, metadata in manifest.items():
        parts = portable(name)
        key = name.lower()
        if key in files or key in dirs:
            raise ValueError("duplicate or conflicting path")
        for i in range(1, len(parts)):
            prefix = "/".join(parts[:i])
            if prefix.lower() in files or dirs.get(prefix.lower(), prefix) != prefix:
                raise ValueError("conflicting parent")
            dirs[prefix.lower()] = prefix
        if (type(metadata) is not tuple or len(metadata) != 2 or
            type(metadata[0]) is not int or not 0 <= metadata[0] <= LIMIT or
            type(metadata[1]) is not str or not HEX.fullmatch(metadata[1])):
            raise ValueError("invalid manifest record")
        total += metadata[0]
        if total > LIMIT:
            raise ValueError("manifest size limit")
        files[key] = name
    return set(dirs.values())

def checked_payloads(path, archive_sha, manifest):
    dirs = manifest_check(manifest)
    compressed = verified_archive(path, archive_sha)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as z:
        raw = z.read(LIMIT+1)
    if len(raw) > LIMIT:
        raise ValueError("expanded archive size limit")
    payloads, seen = {}, set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for member in archive:
            name = member.name
            portable(name)
            if name in seen:
                raise ValueError("duplicate archive member")
            seen.add(name)
            if len(seen) > MAX_FILES*4:
                raise ValueError("too many archive members")
            if member.isdir() and name in dirs and member.size == 0:
                continue
            if (member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or
                member.sparse is not None or name not in manifest or
                member.size != manifest[name][0]):
                raise ValueError("unexpected member type, name or size")
            with archive.extractfile(member) as f:
                data = f.read(member.size+1)
            if (len(data), sha(data)) != manifest[name]:
                raise ValueError("member differs from independent manifest")
            payloads[name] = data
    if payloads.keys() != manifest.keys():
        raise ValueError("missing members")
    return payloads

@contextmanager
def rehearse(path, archive_sha, manifest, *, scratch_parent):
    """Create only an ephemeral private directory; verify bytes before writing.

    The caller supplies an independent trusted manifest and a private scratch
    parent. The allowlist intentionally excludes arbitrary paths/links/metadata.
    Contents are never executed. This is bounded to small rehearsal fixtures.
    """
    payloads = checked_payloads(path, archive_sha, manifest)
    with tempfile.TemporaryDirectory(prefix="restore-rehearsal-", dir=scratch_parent) as tmp:
        root = Path(tmp)
        for name, data in payloads.items():
            dest = root.joinpath(*portable(name))
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as f:
                f.write(data)
            if (dest.stat().st_size, sha(dest.read_bytes())) != manifest[name]:
                raise ValueError("restored file differs")
        yield root
