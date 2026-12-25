"""Offline-only single-pass verification for already downloaded runtime ZIPs."""
from contextlib import ExitStack
from pathlib import Path
import zipfile

from resumable_runtime import must_allow
from stage_runtime import PINS, unpack, verify


class GuardedReader:
    """Check the existing gate before each verification read, not only per ZIP."""
    def __init__(self, stream, allowed):
        self.stream = stream
        self.allowed = allowed
        self.bytes_read = 0

    def read(self, size=-1):
        must_allow(self.allowed)
        data = self.stream.read(size)
        self.bytes_read += len(data)
        return data

    def seek(self, offset, whence=0):
        return self.stream.seek(offset, whence)


def run_local(profile, allowed, pins=PINS):
    """No network and no replacement of existing runtime; keep verified ZIPs on deferral."""
    profile = Path(profile).resolve(strict=True)
    lock = profile / "runtime-stage.lock"
    lock.mkdir()
    try:
        target = profile / "runtime-b13368"
        if target.exists() or target.is_symlink():
            raise FileExistsError("runtime already exists")
        must_allow(allowed)
        # Reject incomplete cache before reading any archive or extracting.
        for pin in pins:
            path = profile / pin.name
            if path.is_symlink() or not path.is_file():
                raise ValueError("complete local archive required")
        verified_bytes = 0
        with ExitStack() as stack:
            archives = []
            for pin in pins:
                must_allow(allowed)
                stream = stack.enter_context((profile / pin.name).open("rb"))
                reader = GuardedReader(stream, allowed)
                verify(reader, pin)
                verified_bytes += reader.bytes_read
                must_allow(allowed)
                # Same open handle; no second lookup or redundant hash pass.
                archives.append(stack.enter_context(zipfile.ZipFile(stream)))
            must_allow(allowed)
            count = unpack(archives, target, allowed=allowed)
        return {"runtime": "b13368", "runtime_executed": False, "files": count,
                "archive_bytes": sum(p.size for p in pins),
                "verification_bytes": verified_bytes, "network_bytes_requested": 0}
    finally:
        lock.rmdir()
