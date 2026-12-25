"""Experimental, pinned llama.cpp ZIP staging. No inference or service changes."""
from dataclasses import dataclass
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import urllib.parse
import urllib.request
import zipfile

CHUNK = 1024 * 1024
MAX_EXPANDED = 5 * 1024**3
MAX_ENTRIES = 4096
BASE = "https://github.com/ggml-org/llama.cpp/releases/download/b13368/"
HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}


@dataclass(frozen=True)
class Pin:
    name: str
    size: int
    sha256: str


PINS = (
    Pin("llama-b13368-bin-win-cuda-12.4-x64.zip", 389543210,
        "3295675782a69300436556f588fc56c3bd09200c6c9a259aca1114c0bcd56654"),
    Pin("cudart-llama-bin-win-cuda-12.4-x64.zip", 391443627,
        "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6"),
)


def checked_url(url):
    p = urllib.parse.urlsplit(url)
    if (p.scheme != "https" or p.hostname not in HOSTS or p.username
            or p.password or p.port not in (None, 443) or p.fragment):
        raise ValueError("unapproved download URL")
    return url


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, checked_url(newurl))


def verify(stream, pin):
    h = hashlib.sha256()
    n = 0
    while block := stream.read(CHUNK):
        n += len(block)
        if n > pin.size:
            raise ValueError("archive exceeds pinned bytes")
        h.update(block)
    if n != pin.size or h.hexdigest() != pin.sha256:
        raise ValueError("archive pin mismatch")
    stream.seek(0)


def download(profile, pin, allowed=lambda: True):
    """Reuse only a verified file; publish a new file without overwrite."""
    dest = profile / pin.name
    if dest.exists():
        with dest.open("rb") as stream:
            verify(stream, pin)
        return dest
    if not allowed():
        raise RuntimeError("resource gate unavailable")
    fd, temp = tempfile.mkstemp(prefix=pin.name + ".", suffix=".part", dir=profile)
    try:
        h = hashlib.sha256()
        n = 0
        with os.fdopen(fd, "wb") as out:
            opener = urllib.request.build_opener(Redirect())
            with opener.open(checked_url(BASE + pin.name), timeout=30) as response:
                checked_url(response.geturl())
                while block := response.read(CHUNK):
                    if not allowed():
                        raise RuntimeError("resource gate unavailable")
                    n += len(block)
                    if n > pin.size:
                        raise ValueError("download exceeds pinned bytes")
                    h.update(block)
                    out.write(block)
            if n != pin.size or h.hexdigest() != pin.sha256:
                raise ValueError("download pin mismatch")
            out.flush()
            os.fsync(out.fileno())
        os.link(temp, dest)  # exclusive publication on NTFS; fail closed if unsupported
        return dest
    finally:
        os.unlink(temp)


def entry_parts(info):
    name = info.filename
    if info.orig_filename != name or info.external_attr & 0x400:
        raise ValueError("ambiguous archive entry")
    # Reject ambiguous Windows paths even when tested on Linux.
    if "\\" in name or name.startswith("/") or not name:
        raise ValueError("unsafe archive path")
    parts = name.rstrip("/").split("/")
    for p in parts:
        if (not p or p in {".", ".."} or p.endswith((" ", "."))
                or any(c in p for c in ':<>|?*"')
                or any(ord(c) < 32 for c in p)
                or re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³]",
                                p.split(".")[0].rstrip(" "), re.IGNORECASE)):
            raise ValueError("unsafe archive path")
    mode = stat.S_IFMT(info.external_attr >> 16)
    if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
        raise ValueError("special archive entry")
    if mode == stat.S_IFDIR and not info.is_dir():
        raise ValueError("ambiguous archive directory")
    if mode == stat.S_IFREG and info.is_dir():
        raise ValueError("ambiguous archive file")
    if info.flag_bits & 1:
        raise ValueError("encrypted archive entry")
    return tuple(parts)


def plan(archives, max_bytes=MAX_EXPANDED, max_entries=MAX_ENTRIES):
    """Preflight all paths before any extraction. Duplicate files fail closed."""
    seen = {}
    files = []
    count = total = 0
    for archive in archives:
        for info in archive.infolist():
            count += 1
            total += info.file_size
            if count > max_entries or total > max_bytes:
                raise ValueError("archive expansion limit")
            parts = entry_parts(info)
            for i in range(1, len(parts) + 1):
                prefix = parts[:i]
                key = tuple(p.casefold() for p in prefix)
                directory = i < len(parts) or info.is_dir()
                old = seen.get(key)
                if old and (old[0] != prefix or not old[1] or not directory):
                    raise ValueError("archive path collision")
                seen[key] = (prefix, directory)
            if not info.is_dir():
                files.append((archive, info, parts))
    return files


def unpack(archives, destination, max_bytes=MAX_EXPANDED, max_entries=MAX_ENTRIES,
           allowed=lambda: True):
    # Caller owns a profile lock; never touch an existing installation.
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("runtime already exists")
    files = plan(archives, max_bytes, max_entries)
    with tempfile.TemporaryDirectory(prefix="runtime-staging-", dir=destination.parent) as temp:
        staging = Path(temp) / "runtime"
        staging.mkdir()
        for archive, info, parts in files:
            dest = staging.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with archive.open(info) as inp, dest.open("xb") as out:
                while block := inp.read(CHUNK):
                    if not allowed():
                        raise RuntimeError("resource gate unavailable")
                    written += len(block)
                    if written > info.file_size:
                        raise ValueError("entry exceeds declared bytes")
                    out.write(block)
            if written != info.file_size:
                raise ValueError("entry size mismatch")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("runtime already exists")
        staging.rename(destination)
    return len(files)


def stage(profile, pins=PINS, fetch=False, allowed=None):
    """Single isolated operation; no archive execution. Stale lock requires review."""
    from contextlib import ExitStack
    if fetch and allowed is None:
        raise ValueError("download requires explicit resource gate")
    if allowed is None:
        allowed = lambda: True
    profile = Path(profile).resolve(strict=True)
    lock = profile / "runtime-stage.lock"
    lock.mkdir()
    try:
        if (profile / "runtime-b13368").exists():
            raise FileExistsError("runtime already exists; inspect instead of replacing")
        if not allowed():
            raise RuntimeError("resource gate unavailable")
        paths = [download(profile, p, allowed) if fetch else profile / p.name for p in pins]
        if not allowed():
            raise RuntimeError("resource gate unavailable")
        with ExitStack() as stack:
            archives = []
            for path, pin in zip(paths, pins):
                stream = stack.enter_context(path.open("rb"))
                verify(stream, pin)
                archives.append(stack.enter_context(zipfile.ZipFile(stream)))
            count = unpack(archives, profile / "runtime-b13368", allowed=allowed)
        return {"files": count, "archive_bytes": sum(p.size for p in pins),
                "runtime": "b13368", "runtime_executed": False}
    finally:
        lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    # Fetch is deliberately exposed only as a library call to a resource-gated wrapper.
    args = parser.parse_args()
    print(json.dumps(stage(args.profile)))
