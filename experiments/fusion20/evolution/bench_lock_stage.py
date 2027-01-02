"""Synthetic comparison. The only paths created belong to a temporary fixture."""
import errno
import json
import os
from pathlib import Path
import stat
import tempfile

from lock_stage import observe


def compare(cases):
    records = []
    baseline = []
    for stage, operation in cases:
        try:
            observe(stage, operation, records)
        except PermissionError:
            # Simplified pre-entry policy vs a generic failure after entry.
            baseline.append("failed" if stage == "publish" else "busy")
        else:
            raise AssertionError("expected a denial")
    stages = [row["stage"] for row in records]
    if stages != ["open_lock", "acquire_byte", "publish"]:
        raise AssertionError("missing or reordered event")
    return dict(records=records, baseline=baseline,
                pre_entry_distinct=[len(set(baseline[:2])), len(set(stages[:2]))])


def simulated():
    def deny():
        raise PermissionError(errno.EACCES, "fixture")
    return compare([(stage, deny) for stage in ("open_lock", "acquire_byte", "publish")])


def windows(parent=None):
    import msvcrt

    def acquire(handle):
        handle.seek(0)
        return msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        a, b, c, d = (Path(tmp) / s for s in ("a", "b", "c", "d"))
        for path in (a, b, c, d):
            path.write_bytes(b"1" if path == c else b"0")
        a.chmod(stat.S_IREAD)
        try:
            with a.open("rb") as reader, b.open("r+b") as owner, b.open("r+b") as other:
                if reader.read() != b"0":
                    raise AssertionError("read control")
                acquire(owner)
                with d.open("rb"):
                    def open_denied():
                        with a.open("r+b"):
                            pass
                    result = compare([("open_lock", open_denied),
                                      ("acquire_byte", lambda: acquire(other)),
                                      ("publish", lambda: c.replace(d))])
        finally:
            a.chmod(stat.S_IREAD | stat.S_IWRITE)
        # Recheck once after all fixture handles close.
        with a.open("r+b"), b.open("r+b") as free:
            acquire(free)
        c.replace(d)
        if c.exists() or d.read_bytes() != b"1":
            raise AssertionError("replace control")
        return result


if __name__ == "__main__":
    print(json.dumps(windows() if os.name == "nt" else simulated()))
