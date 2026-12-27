"""Experimental replay of a *frozen* closed-hour publication plan.

One cooperative writer per hour, under the caller's existing ownership
rules. Local, trusted directories only. Not a multi-file transaction,
power-loss durability guarantee, scheduler, or recovery of unknown plans.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from publish_once import encode, publish_json_once

ARTIFACT_LIMIT = 2 * 1024 * 1024
PLAN_LIMIT = 8 * 1024 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}\.json")
HOUR = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}")


class Conflict(RuntimeError):
    """Existing immutable bytes differ or cannot be authenticated."""


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def _hour_start(hour):
    if not isinstance(hour, str) or not HOUR.fullmatch(hour):
        raise ValueError("invalid closed-hour identifier")
    return datetime.strptime(hour, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)


def _timestamp(value):
    d = datetime.fromisoformat(value)
    if d.utcoffset() != timedelta(0):
        raise ValueError("period must be expressed in UTC")
    return d


def _validate(plan):
    if type(plan) is not dict or set(plan) != {
        "schema", "hour", "feedback_name", "audit_name",
        "feedback", "audit", "hour_record",
    } or type(plan["schema"]) is not int or plan["schema"] != 1:
        raise ValueError("invalid plan schema")
    start = _hour_start(plan["hour"])
    f, a = plan["feedback_name"], plan["audit_name"]
    if (not all(isinstance(s, str) and NAME.fullmatch(s) for s in (f, a))
            or not f.endswith("-feedback.json")
            or not a.startswith("audit-supervision-")
            or f.casefold() == a.casefold()):
        raise ValueError("invalid artifact names")
    feedback, audit, hour = (plan[k] for k in ("feedback", "audit", "hour_record"))
    if not all(type(x) is dict for x in (feedback, audit, hour)):
        raise ValueError("artifacts must be objects")
    link = audit.get("oracle_feedback")
    if (type(link) is not dict or link.get("file") != f
            or link.get("sha256") != digest(feedback)
            or hour.get("source_audit") != a
            or hour.get("source_audit_sha256") != digest(audit)):
        raise ValueError("invalid artifact hash chain")
    if (_timestamp(hour.get("period_start_utc", "")) != start
            or _timestamp(hour.get("period_end_utc", "")) != start + timedelta(hours=1)):
        raise ValueError("invalid closed-hour period")
    for obj in (feedback, audit, hour):
        if len(encode(obj)) > ARTIFACT_LIMIT:
            raise ValueError("artifact exceeds budget")
    if len(encode(plan)) > PLAN_LIMIT:
        raise ValueError("plan exceeds budget")


def _plain(st):
    # lstat must also reject directory junctions / other reparse attributes.
    return not (stat.S_ISLNK(st.st_mode) or
                getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _directory(path):
    st = path.lstat()
    if not _plain(st) or not stat.S_ISDIR(st.st_mode):
        raise ValueError("expected existing plain local directory")
    return path


def _locations(root, hour):
    _hour_start(hour)
    root = _directory(Path(root))
    plans = _directory(root / "hourly-publication-plans")
    hours = _directory(root / "hourly-comparison")
    return root, plans / (hour + ".plan.json"), hours / (hour + ".json")


def _identity(st):
    # ctime and nlink can change when a concurrent cooperative publisher
    # unlinks its .pending alias. They are intentionally not compared.
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def _regular(st):
    # Without a file identity we cannot establish that the descriptor
    # corresponds to the observed path (qualify on the target filesystem).
    return _plain(st) and stat.S_ISREG(st.st_mode) and st.st_ino != 0


def _read(path, limit):
    try:
        before = path.lstat()
    except FileNotFoundError:
        return None
    if not _regular(before):
        raise Conflict("existing name is not an identifiable plain regular file")
    if before.st_size > limit:
        raise Conflict("existing file exceeds budget")
    extra = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        with open(path, "rb", opener=lambda name, flags: os.open(name, flags | extra)) as stream:
            opened = os.fstat(stream.fileno())
            if not _regular(opened) or _identity(opened) != _identity(before):
                raise Conflict("existing file changed before read")
            data = stream.read(limit + 1)
            final = os.fstat(stream.fileno())
            if not _regular(final) or _identity(final) != _identity(before):
                raise Conflict("existing file changed during read")
        after = path.lstat()
        if (not _regular(after) or _identity(after) != _identity(before)
                or len(data) != before.st_size):
            raise Conflict("existing name changed during read")
    except OSError:
        raise Conflict("existing file unavailable during read") from None
    if len(data) > limit:
        raise Conflict("existing file exceeds budget")
    return data


def _matches(path, expected, limit):
    existing = _read(path, limit)
    if existing is None:
        return False
    if existing != expected:
        raise Conflict("existing immutable bytes differ")
    return True


def _publish_or_adopt(path, obj, limit):
    wanted = encode(obj)
    if _matches(path, wanted, limit):
        return "adopted"
    try:
        receipt = publish_json_once(path, obj, max_bytes=limit)
    except FileExistsError:
        if _matches(path, wanted, limit):
            return "adopted"
        raise Conflict("publication collision without matching bytes")
    if not _matches(path, wanted, limit):
        raise Conflict("published artifact missing")
    if receipt["sha256"] != hashlib.sha256(wanted).hexdigest():
        raise Conflict("publication digest differs")
    # Leave any private residual staging alias alone, per publish_once.
    return "created_cleanup_pending" if receipt["cleanup_pending"] else "created"


def _entries(root, hour_path, plan):
    return (
        (root / plan["feedback_name"], plan["feedback"]),
        (root / plan["audit_name"], plan["audit"]),
        (hour_path, plan["hour_record"]),
    )


def publish_bundle(root, plan):
    """Freeze a canonical plan, then publish feedback, audit, hour in order.

    Existing final names may be adopted only with the same already frozen
    plan and exact canonical bytes; refuse legacy/orphan artifacts.
    Return per-artifact disposition; readers must still verify the chain.
    The caller must not rebuild a plan from changing live state on retry.
    """
    # Validate a stable copy; no mutable caller object used after this point.
    plan = json.loads(encode(plan))
    _validate(plan)
    root, plan_path, hour_path = _locations(root, plan["hour"])
    entries = _entries(root, hour_path, plan)
    frozen = _matches(plan_path, encode(plan), PLAN_LIMIT)
    present = [_matches(path, encode(obj), ARTIFACT_LIMIT) for path, obj in entries]
    if not frozen and any(present):
        # A concurrent same-plan writer may have won after our first read.
        if not _matches(plan_path, encode(plan), PLAN_LIMIT):
            raise Conflict("artifact without a frozen plan")
    plan_status = _publish_or_adopt(plan_path, plan, PLAN_LIMIT)
    states = [_publish_or_adopt(path, obj, ARTIFACT_LIMIT) for path, obj in entries]
    return {"plan_sha256": digest(plan), "plan": plan_status,
            "feedback": states[0], "audit": states[1], "hour": states[2]}


def resume_bundle(root, hour):
    """Resume only from the persisted canonical plan, never from new inputs."""
    _, path, _ = _locations(root, hour)
    data = _read(path, PLAN_LIMIT)
    if data is None:
        raise Conflict("no frozen plan to resume")
    plan = json.loads(data)
    if encode(plan) != data:
        raise Conflict("noncanonical frozen plan")
    _validate(plan)
    if plan["hour"] != hour:
        raise Conflict("plan hour differs from name")
    return publish_bundle(root, plan)
