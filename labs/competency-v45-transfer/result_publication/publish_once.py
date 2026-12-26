"""Experimental, write-once JSON publication for a trusted local directory.

This protects readers against process interruption, not all power-loss,
network filesystem, malicious-writer or multi-file transaction scenarios.
No scheduler/lease changes; callers keep their existing ownership rules.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True,
                       allow_nan=False) + "\n").encode("utf-8")


def _write_synced(stream, data):
    if stream.write(data) != len(data):
        raise OSError("short result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish_json_once(destination, obj, *, max_bytes=1024 * 1024):
    """Stage complete bytes, sync, then create the final name without replace.

    Returns the committed hash and whether only the private staging name
    remains to be unlinked. Never edits/deletes existing final names.
    Hard-link support is required: errors fail closed, no copy fallback.
    Readers must ignore .pending files; stale ones are never reused.
    """
    dst = Path(destination)
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("invalid result budget")
    payload = encode(obj)
    if len(payload) > max_bytes:
        raise ValueError("result exceeds budget")
    digest = hashlib.sha256(payload).hexdigest()
    fd, name = tempfile.mkstemp(prefix=".result-", suffix=".pending", dir=dst.parent)
    stage = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            _write_synced(stream, payload)
        # Both names are in the same directory/volume. The destination
        # must not exist; link() fails rather than replacing on collision.
        os.link(stage, dst)
    except BaseException as exc:
        try:
            stage.unlink()
        except OSError:
            # Do not mask the acquisition/write error or edit a final file.
            exc.add_note("temporary name may require operator cleanup")
        raise
    cleanup_pending = False
    try:
        stage.unlink()
    except OSError:
        # Publishing succeeded; only unlink this alias later, never edit it.
        cleanup_pending = True
    return {"sha256": digest, "cleanup_pending": cleanup_pending}
