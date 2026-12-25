"""One-shot resumable pinned artifact staging, no executable inference."""
from contextlib import ExitStack
import os
from pathlib import Path
import re
import urllib.request
import zipfile

from stage_runtime import BASE, CHUNK, PINS, Redirect, checked_url, unpack, verify


class Deferred(RuntimeError):
    """Stop without discarding recoverable prefix bytes."""


def must_allow(allowed):
    if not allowed():
        raise Deferred("resource gate unavailable")


def resume_download(profile, pin, allowed, opener=None):
    """Resume a private prefix, but only publish a fully verified artifact.

    Caller owns runtime-stage.lock for the entire operation. Prefixes are never
    trusted as executables; the final SHA-256 pin is mandatory.
    """
    must_allow(allowed)
    dest = profile / pin.name
    partial = profile / (pin.name + "." + pin.sha256 + ".part")
    if dest.exists() or dest.is_symlink():
        if dest.is_symlink() or not dest.is_file():
            raise ValueError("unexpected archive object")
        with dest.open("rb") as stream:
            verify(stream, pin)
        return dest
    if partial.is_symlink() or (partial.exists() and not partial.is_file()):
        raise ValueError("unexpected prefix object")
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > pin.size:
        raise ValueError("prefix exceeds pinned bytes")
    if offset < pin.size:
        req = urllib.request.Request(checked_url(BASE + pin.name),
                                     headers={"Accept-Encoding": "identity"})
        if offset:
            req.add_header("Range", f"bytes={offset}-")
        if opener is None:
            opener = urllib.request.build_opener(Redirect())
        with opener.open(req, timeout=15) as response:
            checked_url(response.geturl())
            status = response.status
            headers = response.headers
            if headers.get("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("unexpected response encoding")
            remaining = pin.size - offset
            if offset or status == 206:
                match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)",
                                     headers.get("Content-Range", ""))
                if status != 206 or not match or tuple(map(int, match.groups())) != (
                        offset, pin.size-1, pin.size):
                    raise ValueError("unapproved resume response")
            elif status != 200 or headers.get("Content-Range") is not None:
                raise ValueError("unexpected full response")
            length = headers.get("Content-Length")
            if length is not None and (not length.isdecimal() or int(length) != remaining):
                raise ValueError("response length mismatch")
            must_allow(allowed)
            # Do not open the prefix until response bounds have been validated.
            with partial.open("ab" if partial.exists() else "xb") as out:
                if out.tell() != offset:
                    raise ValueError("prefix size changed")
                try:
                    while True:
                        must_allow(allowed)
                        block = response.read(min(CHUNK, remaining + 1))
                        if not block:
                            break
                        if len(block) > remaining:
                            raise ValueError("response exceeds pinned bytes")
                        out.write(block)
                        remaining -= len(block)
                finally:
                    out.flush()
                    os.fsync(out.fileno())
            if remaining:
                raise Deferred("response interrupted; prefix retained")
    must_allow(allowed)
    with partial.open("rb") as stream:
        verify(stream, pin)
    # Fail closed if a file already exists; preserve the prefix on errors.
    os.link(partial, dest)
    partial.unlink()
    return dest


def run(profile, allowed, pins=PINS, opener=None):
    profile = Path(profile).resolve(strict=True)
    lock = profile / "runtime-stage.lock"
    lock.mkdir()
    try:
        target = profile / "runtime-b13368"
        if target.exists() or target.is_symlink():
            raise FileExistsError("runtime already exists")
        paths = []
        for pin in pins:
            paths.append(resume_download(profile, pin, allowed, opener))
        must_allow(allowed)
        with ExitStack() as stack:
            archives = []
            for path, pin in zip(paths, pins):
                must_allow(allowed)
                stream = stack.enter_context(path.open("rb"))
                verify(stream, pin)
                archives.append(stack.enter_context(zipfile.ZipFile(stream)))
            count = unpack(archives, target, allowed=allowed)
        return {"runtime": "b13368", "runtime_executed": False, "files": count,
                "archive_bytes": sum(p.size for p in pins)}
    finally:
        lock.rmdir()
