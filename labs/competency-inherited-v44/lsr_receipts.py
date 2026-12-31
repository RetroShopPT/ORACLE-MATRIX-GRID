"""Read-only supplement for pinned LSR block receipts. No admission or writes."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
import math
import re

from lsr_pairs import require
import lsr_resume as lr


def _unique(items):
    result = dict(items)
    require(len(items) == len(result))
    return result


def _stamp(value):
    require(type(value) is str and "T" in value)
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() == timedelta(0))
    return stamp


def _seconds(value, *, zero=False):
    require(type(value) in (float, int) and 0 <= value <= 86400 and math.isfinite(value))
    require(zero or value > 0)
    return value


def _positive(value):
    require(type(value) is int and value > 0)


def _pin(value):
    require(type(value) is str and re.fullmatch("[0-9a-f]{64}", value))


def _check_meta(meta, previous, plan_hash, batch):
    require(type(meta) is dict and set(meta) == {
        "started", "finished", "admission", "batch_size", "generation_seconds",
        "load_seconds", "seconds", "peak_bytes", "plan_sha256"})
    require(meta["plan_sha256"] == plan_hash)
    _positive(meta["batch_size"])
    require(meta["batch_size"] == batch)
    _positive(meta["peak_bytes"])
    admission = meta["admission"]
    require(type(admission) is dict and set(admission) == {"attempts", "wait_seconds"})
    _positive(admission["attempts"])
    _seconds(admission["wait_seconds"], zero=True)
    start, end = _stamp(meta["started"]), _stamp(meta["finished"])
    require(start < end and (previous is None or start >= previous))
    total = _seconds(meta["seconds"])
    gen = meta["generation_seconds"]
    require(type(gen) is dict and set(gen) == {"baseline", "candidate"})
    # The monotonic timer begins before the two UTC timestamps.
    elapsed = (end - start).total_seconds()
    require(elapsed <= total + 0.002)
    require(_seconds(meta["load_seconds"]) + sum(map(_seconds, gen.values())) <= elapsed + 0.002)
    return end


def verify(xs, spec, receipts, *, pins, anchor, plan_hash, batch):
    """Use externally saved pins in block order. The caller authenticates the plan."""
    _pin(anchor)
    _pin(plan_hash)
    _positive(batch)
    require(0 < len(receipts) == len(pins) <= 30)
    require(spec["width"] == 20)
    rows = []
    end = None
    for data, expected in zip(receipts, pins):
        _pin(expected)
        require(type(data) is bytes and 0 < len(data) <= 65536)
        require(sha256(data).hexdigest() == expected)
        try:
            item = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique)
            require(type(item) is dict and set(item) == {"record", "meta"})
            end = _check_meta(item["meta"], end, plan_hash, batch)
            require(type(item["record"]) is dict and type(item["record"].get("score")) is dict)
            rows.append(item["record"])
        except (KeyError, TypeError, RecursionError, OverflowError) as exc:
            raise ValueError("invalid receipt") from exc
    return lr.inspect(xs, spec, rows, anchor=anchor)
