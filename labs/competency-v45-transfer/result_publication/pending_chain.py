"""Read-only validation of an explicitly pinned sequence of pending receipts.

No filesystem access, coordinator, reconstruction, publication or inference.
The caller supplies immutable bytes in chronological order and separately
trusted endpoint digests. Matching a chain does not establish that the
underlying machine ran, or that its reports are complete or true.
"""
import datetime as dt
import hashlib
import json
import math
import re

_MAX_HOURS = 168
_MAX_RECEIPT_BYTES = 2*1024*1024
_MAX_TOTAL_BYTES = 32*1024*1024
_HOUR = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}")
_SHA = re.compile(r"[0-9a-f]{64}")


class PendingChainError(ValueError):
    """Sanitized failure category; no payload content or paths."""


def _hour(value):
    if type(value) is not str or not _HOUR.fullmatch(value):
        raise PendingChainError("invalid_hour")
    try:
        return dt.datetime.strptime(value,"%Y-%m-%dT%H").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise PendingChainError("invalid_hour") from None


def _pairs(items):
    result = {}
    for key,value in items:
        if key in result:
            raise PendingChainError("duplicate_json_key")
        result[key]=value
    return result


def _constant(_):
    raise PendingChainError("nonfinite_json")


def _float(value):
    number=float(value)
    if not math.isfinite(number):
        raise PendingChainError("nonfinite_json")
    return number


def _object(raw):
    try:
        obj=json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                       parse_constant=_constant, parse_float=_float)
    except PendingChainError:
        raise
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        raise PendingChainError("invalid_json") from None
    if type(obj) is not dict:
        raise PendingChainError("invalid_object")
    return obj


def verify_pending_window(records, *, first_hour, last_hour, first_sha256,
                          tip_sha256, required_metrics, allow_legacy_anchor=False,
                          allow_missing_link_hour=False):
    """Validate inclusive contiguous closed UTC hours and immediate SHA links.

    Each nonlegacy receipt must be schema 1 with matching closed_hour_utc,
    explicit unobserved/pending markers and exactly the required null
    metrics. The legacy anchor option is narrowly scoped to the first
    independently pinned old receipt without a schema/hour/metrics; its
    pending markers are still checked. Missing predecessor hour metadata
    requires a separate explicit compatibility option; digest and interval
    checks are never waived. Never follow path fields or nested old-chain
    copies, which are not evidence of additional observed hours.
    """
    first,last=_hour(first_hour),_hour(last_hour)
    count=int((last-first)//dt.timedelta(hours=1))+1
    if count<1 or count>_MAX_HOURS or type(records) not in (tuple,list) or len(records)!=count:
        raise PendingChainError("window_length")
    if any(type(x) is not bool for x in (allow_legacy_anchor,allow_missing_link_hour)):
        raise PendingChainError("invalid_compatibility_option")
    if any(type(s) is not str or not _SHA.fullmatch(s) for s in (first_sha256,tip_sha256)):
        raise PendingChainError("invalid_endpoint_digest")
    if (type(required_metrics) not in (tuple,list) or not 1<=len(required_metrics)<=128
        or any(type(key) is not str or not key or len(key)>128 for key in required_metrics)
        or len(set(required_metrics))!=len(required_metrics)):
        raise PendingChainError("invalid_metric_contract")
    if any(type(raw) is not bytes or not 1<=len(raw)<=_MAX_RECEIPT_BYTES for raw in records):
        raise PendingChainError("receipt_byte_limit")
    if sum(map(len,records))>_MAX_TOTAL_BYTES:
        raise PendingChainError("total_byte_limit")
    hashes=[hashlib.sha256(raw).hexdigest() for raw in records]
    if hashes[0]!=first_sha256 or hashes[-1]!=tip_sha256:
        raise PendingChainError("endpoint_digest_mismatch")

    missing_link_hours=legacy_anchors=metric_slots=0
    metrics=set(required_metrics)
    previous_hour=None
    for i,raw in enumerate(records):
        hour=(first+dt.timedelta(hours=i)).isoformat()[:13]
        obj=_object(raw)
        if (obj.get("hour"+hour[-2:]+"_observed") is not False or
            obj.get("hour"+hour[-2:]+"_reconstruction_pending") is not True):
            raise PendingChainError("not_explicitly_pending")

        if (i==0 and allow_legacy_anchor and "schema" not in obj and
            "closed_hour_utc" not in obj and "closed_hour_metrics" not in obj):
            legacy_anchors+=1
        else:
            if type(obj.get("schema")) is not int or obj["schema"]!=1:
                raise PendingChainError("invalid_schema")
            if obj.get("closed_hour_utc")!=hour:
                raise PendingChainError("hour_mismatch")
            given=obj.get("closed_hour_metrics")
            if type(given) is not dict or set(given)!=metrics:
                raise PendingChainError("metric_contract_mismatch")
            if any(value is not None for value in given.values()):
                raise PendingChainError("unobserved_metric_not_null")
            metric_slots+=len(metrics)
        if i:
            link=obj.get("previous_pending")
            if type(link) is not dict or link.get("sha256")!=hashes[i-1]:
                raise PendingChainError("previous_digest_mismatch")
            if "closed_hour_utc" not in link and allow_missing_link_hour:
                missing_link_hours+=1
            elif link.get("closed_hour_utc")!=previous_hour:
                raise PendingChainError("previous_hour_mismatch")
        previous_hour=hour

    return {"first_hour":first_hour,"last_hour":last_hour,
            "pending_receipts":count,"immediate_links_verified":count-1,
            "legacy_anchors_without_metric_contract":legacy_anchors,
            "links_without_declared_hour":missing_link_hours,
            "null_metric_slots_verified":metric_slots,
            "observed_hours_proven":0, "source_reconstruction_proven":False}
