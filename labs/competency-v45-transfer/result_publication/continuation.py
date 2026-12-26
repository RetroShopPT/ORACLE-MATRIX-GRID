"""Experimental, explicit preparation after a proven pre-inference refusal.

No lock acquisition, model loading, scheduler changes, or retry execution.
Trusted local directories and cooperating writers only; partial successors
are fail-closed and require inspection, never overwritten or auto-deleted.
"""
import datetime as dt
import errno
import hashlib
import json
import math
import os
from pathlib import Path
import re

from publish_once import encode, publish_json_once

FILES = frozenset({
    "holdout.json", "freeze-result.json", "evaluate_candidate.py",
    "evaluate_candidate.baseline.py", "token_contract.py",
    "test_token_contract.py", "paired_run.py", "test_paired_run.py",
    "frozen_transfer.py", "preflight.py", "test_preflight.py",
})
FIELDS = frozenset({
    "status", "lease_acquired", "model_evaluated", "training", "promoted",
    "candidate_report_sha256", "holdout_sha256", "completed_pairs",
    "last_resources", "error", "lease_label", "lease_errno", "utc",
})
MANIFEST = "continuation-ready.json"
RESULT = "inference-result.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(value):
    if not isinstance(value, str) or re.fullmatch(r"[a-f0-9]{64}", value) is None:
        raise ValueError("invalid digest pin")


def ordinary(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError("linked input not supported")


def read_pinned(path, expected, limit=1024*1024):
    pin(expected)
    ordinary(path)
    if not path.is_file():
        raise ValueError("missing input")
    with path.open("rb") as stream:
        data = stream.read(limit+1)
    if len(data)>limit or digest(data)!=expected:
        raise ValueError("input budget or digest mismatch")
    return data


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(data):
    return json.loads(data, object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def qualify(data, report_sha, holdout_sha, *, predecessor_finished):
    """Only the observed legacy worker EACCES shape, never an evaluated result."""
    pin(report_sha)
    pin(holdout_sha)
    if predecessor_finished is not True:
        raise ValueError("previous process not confirmed finished")
    obj = decode(data)
    if not isinstance(obj, dict) or set(obj)!=FIELDS:
        raise ValueError("unknown or incomplete attempt contract")
    if (obj["status"]!="deferred" or obj["error"]!="lease_unavailable"
        or obj["lease_label"]!="worker" or type(obj["lease_errno"]) is not int
        or obj["lease_errno"]!=errno.EACCES or type(obj["completed_pairs"]) is not int
        or obj["completed_pairs"]!=0
        or any(obj[k] is not False for k in ("lease_acquired","model_evaluated","training","promoted"))
        or obj["candidate_report_sha256"]!=report_sha or obj["holdout_sha256"]!=holdout_sha):
        raise ValueError("not a proven pre-inference worker refusal")
    resources = obj["last_resources"]
    if (not isinstance(resources, dict) or set(resources)!={"temp_c","free_mib","util_percent"}
        or any(type(v) not in (int,float) or not math.isfinite(v) for v in resources.values())
        or resources["free_mib"]<0 or not 0<=resources["util_percent"]<=100):
        raise ValueError("invalid historical evidence")
    if not isinstance(obj["utc"], str):
        raise ValueError("invalid timestamp")
    timestamp = dt.datetime.fromisoformat(obj["utc"].replace("Z","+00:00"))
    if timestamp.utcoffset()!=dt.timedelta(0):
        raise ValueError("timestamp must be UTC")
    return obj


def inputs(source, result_sha, report_sha, holdout_sha, pins, *, predecessor_finished):
    source = Path(source)
    ordinary(source)
    if not source.is_dir() or (source/"PAUSE").exists():
        raise ValueError("source unavailable or paused")
    if set(pins)!=FILES or pins["holdout.json"]!=holdout_sha:
        raise ValueError("incomplete or inconsistent artifact allowlist")
    data = read_pinned(source/RESULT, result_sha, 16*1024)
    qualify(data, report_sha, holdout_sha, predecessor_finished=predecessor_finished)
    return {name:read_pinned(source/name, pins[name]) for name in sorted(FILES)}


def successor(source, result_sha):
    pin(result_sha)
    source = Path(source)
    return source.with_name(source.name+"-retry-"+result_sha[:16])


def manifest(source, result_sha, report_sha, holdout_sha, pins):
    return dict(schema=1, state="prepared_not_executed", source=Path(source).name,
                previous_result_sha256=result_sha, candidate_report_sha256=report_sha,
                holdout_sha256=holdout_sha, artifact_sha256=dict(pins),
                fresh_resource_checks_required=True, existing_leases_required=True,
                automatic_execution=False)


def prepare(source, result_sha, report_sha, holdout_sha, pins, *, predecessor_finished):
    """Copy pinned artifacts to one deterministic, exclusive successor.

    Caller must confirm predecessor exit and no other work for this hypothesis.
    The predecessor stays untouched. A complete manifest is published last.
    No successful manifest means no eligible execution.
    """
    source = Path(source)
    files = inputs(source,result_sha,report_sha,holdout_sha,pins,
                   predecessor_finished=predecessor_finished)
    dst = successor(source,result_sha)
    dst.mkdir(exist_ok=False)
    for name,data in files.items():
        with (dst/name).open("xb") as stream:
            if stream.write(data)!=len(data):
                raise OSError("short artifact write")
            stream.flush()
            os.fsync(stream.fileno())
        read_pinned(dst/name,pins[name])
    # Revalidate original pins and pause immediately before manifest commit.
    inputs(source,result_sha,report_sha,holdout_sha,pins,
           predecessor_finished=predecessor_finished)
    receipt = publish_json_once(dst/MANIFEST,
                                manifest(source,result_sha,report_sha,holdout_sha,pins))
    return dst, receipt


def verify_ready(source, result_sha, report_sha, holdout_sha, pins, *, predecessor_finished):
    """Revalidate both profiles; does not authorize or acquire a lease."""
    inputs(source,result_sha,report_sha,holdout_sha,pins,
           predecessor_finished=predecessor_finished)
    dst = successor(source,result_sha)
    ordinary(dst)
    if not dst.is_dir() or any((dst/n).exists() for n in (RESULT,"PAUSE")):
        raise ValueError("successor unavailable, paused or already attempted")
    entry = dst/MANIFEST
    ordinary(entry)
    with entry.open("rb") as stream:
        raw = stream.read(64*1024+1)
    if len(raw)>64*1024 or raw!=encode(manifest(source,result_sha,report_sha,holdout_sha,pins)):
        raise ValueError("successor manifest mismatch")
    for name,expected in pins.items():
        read_pinned(dst/name,expected)
    return dst
