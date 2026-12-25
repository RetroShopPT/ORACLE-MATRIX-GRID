"""Resumable offline ZIP entry staging; never executes a runtime.

Checkpoints live only in a trusted, isolated profile. Their SHA-256/CRC detects
accidental corruption; a hostile writer able to change both data and metadata
is outside this local-cache trust boundary. Source ZIPs are fully pinned anew
on every attempt. No checkpoint ever replaces an existing runtime.
"""
from contextlib import ExitStack
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import zipfile
import zlib

from local_stage import GuardedReader
from resumable_runtime import must_allow
from stage_runtime import CHUNK, PINS, plan, verify


def plain(path, directory=False):
    mode = path.lstat()
    if getattr(mode, "st_file_attributes", 0) & 0x400:
        raise ValueError("reparse point in checkpoint")
    if not (stat.S_ISDIR(mode.st_mode) if directory else stat.S_ISREG(mode.st_mode)):
        raise ValueError("unexpected checkpoint filesystem object")


def fingerprint(pins):
    return hashlib.sha256(json.dumps([asdict(p) for p in pins],
                                     sort_keys=True).encode()).hexdigest()


def read_payload(source, expected_size, allowed, out=None):
    digest = hashlib.sha256()
    crc = total = 0
    while True:
        must_allow(allowed)
        block = source.read(CHUNK)
        if not block:
            break
        total += len(block)
        if total > expected_size:
            raise ValueError("entry exceeds declared bytes")
        digest.update(block)
        crc = zlib.crc32(block, crc)
        if out is not None:
            out.write(block)
    if total != expected_size:
        raise ValueError("entry size mismatch")
    return digest.hexdigest(), crc


def expected_record(identity, index, info, parts):
    return {"source": identity, "index": index, "path": list(parts),
            "bytes": info.file_size, "crc32": info.CRC}


def validate_entry(entry, expected, allowed):
    plain(entry, directory=True)
    if {p.name for p in entry.iterdir()} != {"payload", "record.json"}:
        raise ValueError("unexpected checkpoint contents")
    payload, record = entry/"payload", entry/"record.json"
    plain(payload)
    plain(record)
    if record.stat().st_size > 32768:
        raise ValueError("oversized checkpoint record")
    saved = json.loads(record.read_bytes())
    if not isinstance(saved, dict):
        raise ValueError("invalid checkpoint record")
    digest = saved.pop("sha256", None)
    if saved != expected or not isinstance(digest, str) or len(digest) != 64:
        raise ValueError("checkpoint provenance mismatch")
    with payload.open("rb") as stream:
        actual, crc = read_payload(stream, expected["bytes"], allowed)
    if actual != digest or crc != expected["crc32"]:
        raise ValueError("checkpoint payload integrity mismatch")
    return payload


def save_entry(cache, target, archive, info, expected, allowed):
    # A completed entry becomes visible in one directory rename. On normal
    # deferral the temp dir is removed, and prior completed entries survive.
    with tempfile.TemporaryDirectory(prefix="entry-", dir=cache) as tmp:
        stage = Path(tmp)/"complete"
        stage.mkdir()
        with archive.open(info) as inp, (stage/"payload").open("xb") as out:
            digest, crc = read_payload(inp, info.file_size, allowed, out)
            if crc != info.CRC:
                raise ValueError("entry CRC mismatch")
            out.flush()
            os.fsync(out.fileno())
        with (stage/"record.json").open("x", encoding="utf-8") as meta:
            json.dump({**expected, "sha256": digest}, meta, sort_keys=True)
            meta.flush()
            os.fsync(meta.fileno())
        must_allow(allowed)
        if target.exists() or target.is_symlink():
            raise FileExistsError("checkpoint already exists")
        stage.rename(target)
    return target/"payload"


SMALL_ENTRY_LIMIT = 64 * 1024**2


def entry_order(files):
    """Complete small entries first; immutable plan indices identify checkpoints."""
    def key(item):
        index, (_, info, _) = item
        large = info.file_size > SMALL_ENTRY_LIMIT
        return (large, info.file_size if large else index, index)
    return sorted(enumerate(files), key=key)


def run_checkpoint(profile, allowed, pins=PINS, stats=None):
    profile = Path(profile).resolve(strict=True)
    lock = profile/"runtime-stage.lock"
    lock.mkdir()
    stats = {} if stats is None else stats
    stats.update(new_entries=0, new_bytes=0, reused_entries=0, reused_bytes=0,
                 verification_bytes=0, planned_entries=0, planned_bytes=0)
    try:
        target = profile/"runtime-b13368"
        if target.exists() or target.is_symlink():
            raise FileExistsError("runtime already exists")
        must_allow(allowed)
        identity = fingerprint(pins)
        with ExitStack() as stack:
            archives = []
            for pin in pins:
                must_allow(allowed)
                path = profile/pin.name
                plain(path)
                stream = stack.enter_context(path.open("rb"))
                reader = GuardedReader(stream, allowed)
                verify(reader, pin)
                stats["verification_bytes"] += reader.bytes_read
                archives.append(stack.enter_context(zipfile.ZipFile(stream)))
            files = plan(archives)
            stats.update(planned_entries=len(files),
                         planned_bytes=sum(info.file_size for _, info, _ in files))
            must_allow(allowed)
            cache = profile/("runtime-checkpoints-"+identity)
            cache.mkdir(exist_ok=True)
            plain(cache, directory=True)
            # Do not silently adopt stale temp directories, unknown files, or
            # checkpoints from another layout. Leave them for operator review.
            names = {f"{i:05d}" for i in range(len(files))}
            if any(p.name not in names for p in cache.iterdir()):
                raise ValueError("unexpected checkpoint cache entry")
            payloads = []
            for index, (archive, info, parts) in entry_order(files):
                must_allow(allowed)
                entry = cache/f"{index:05d}"
                expected = expected_record(identity, index, info, parts)
                if entry.exists() or entry.is_symlink():
                    payload = validate_entry(entry, expected, allowed)
                    stats["reused_entries"] += 1
                    stats["reused_bytes"] += info.file_size
                else:
                    payload = save_entry(cache, entry, archive, info, expected, allowed)
                    stats["new_entries"] += 1
                    stats["new_bytes"] += info.file_size
                payloads.append((payload, parts))
            # Assemble without a second full copy, on the same volume. All
            # original entries were read/CRC checked or rehashed in this attempt.
            # Remove our checkpoint links only after atomic publication.
            with tempfile.TemporaryDirectory(prefix="runtime-staging-", dir=profile) as tmp:
                stage = Path(tmp)/"runtime"
                stage.mkdir()
                for payload, parts in payloads:
                    must_allow(allowed)
                    dest = stage.joinpath(*parts)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    os.link(payload, dest)
                must_allow(allowed)
                if target.exists() or target.is_symlink():
                    raise FileExistsError("runtime already exists")
                stage.rename(target)
            # Cleanup is optional for correctness. Do not delete unknown data.
            for payload, _ in payloads:
                try:
                    payload.unlink()
                    (payload.parent/"record.json").unlink()
                    payload.parent.rmdir()
                except OSError:
                    stats["cleanup_pending"] = True
            try:
                cache.rmdir()
            except OSError:
                stats["cleanup_pending"] = True
        return {"runtime": "b13368", "runtime_executed": False, "files": len(files),
                "archive_bytes": sum(p.size for p in pins),
                "network_bytes_requested": 0, **stats}
    finally:
        lock.rmdir()
