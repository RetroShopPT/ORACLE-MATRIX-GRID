"""Offline v46 CCR preflight. No persistence, scheduler or training calls."""
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import time


class Unavailable(Exception):
    """Only evidence problems are recoverable here."""


@dataclass(frozen=True)
class Decision:
    reason: str
    batch: object = None
    digest: str | None = None


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise Unavailable("duplicate_field")
        result[key] = value
    return result


def _parse(raw):
    try:
        return json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise Unavailable("unreadable_json") from exc


def _read(read, name):
    try:
        return read(name)
    except OSError as exc:
        raise Unavailable("read_error") from exc


def snapshot(read, clock):
    """One bounded attempt. Bind the report to the bytes actually parsed."""
    raw = _read(read, "report46.json")
    report = _parse(raw)
    if type(report) is not dict or report.get("ok") is not True:
        raise Unavailable("negative_report")
    count = report.get("comparisons")
    if type(count) is not int or count != 64000:
        raise Unavailable("comparison_count")
    vectors = _read(read, "vectors46.json")
    if raw != _read(read, "report46.json"):
        raise Unavailable("unstable_report")
    digest = sha256(vectors).hexdigest()
    if digest != report.get("sha"):
        raise Unavailable("vector_digest")
    rows = _parse(vectors)
    if type(rows) is not list or len(rows) != 100 * 128:
        raise Unavailable("vector_count")
    stamp = report.get("time")
    if type(stamp) not in (int, float) or not 0 <= stamp < 2**53:
        raise Unavailable("timestamp")
    now = clock()
    if not math.isfinite(now) or not 0 <= now - stamp < 10800:
        raise Unavailable("freshness")
    return sha256(raw).digest(), digest, rows


def prepare(read, warmup, build, clock=time.time):
    """build must be pure and use the supplied rows, including all domain checks.

    No run directory or model updates before a caller checks the decision
    and separately acquires all operational permissions.
    """
    try:
        first, _, _rows = snapshot(read, clock)
    except Unavailable as exc:
        return Decision(str(exc))
    del _rows
    warmup()
    try:
        current, digest, rows = snapshot(read, clock)
    except Unavailable as exc:
        return Decision(str(exc))
    if first != current:
        return Decision("replaced_report")
    batch = build(rows)
    try:
        final, _, _ = snapshot(read, clock)
    except Unavailable as exc:
        return Decision(str(exc))
    if current != final:
        return Decision("replaced_report")
    return Decision("prepared", batch, digest)
