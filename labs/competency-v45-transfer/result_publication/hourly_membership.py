"""Experimental closed-hour reconstruction; read-only, no publication or scheduler.

Use only on a trusted, quiescent runs directory under the caller's existing
coordination policy. No global snapshot or protection from hostile writers.
An incomplete scan raises ScanError: do not publish partial counters.
"""
import collections
import datetime as dt
import hashlib
import json
import math
import os
import stat


class ScanError(RuntimeError):
    """Sanitized failure category (no report content or absolute path)."""


def _plain(st):
    # Reject symlinks, including Windows junctions/reparse points.
    return not (stat.S_ISLNK(st.st_mode) or
                getattr(st, "st_file_attributes", 0) & 0x400)


def _identity(st, *, windows=None):
    """Compare like-for-like metadata across lstat/fstat on each platform.

    On Windows CPython 3.12+ exposes the creation timestamp separately.
    st_ctime_ns is deprecated there and can differ between these APIs for
    an otherwise unchanged file. Keep device, nonzero file ID, size,
    modification time and creation time; fail closed if unavailable.
    On POSIX retain the metadata-change timestamp. Neither contract is
    an atomic snapshot or robust against a hostile writer.
    """
    if windows is None:
        windows = os.name == "nt"
    if windows:
        stamp = getattr(st, "st_birthtime_ns", None)
        if type(stamp) is not int or type(st.st_ino) is not int or st.st_ino == 0:
            raise ScanError("missing_file_identity")
    else:
        stamp = st.st_ctime_ns
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, stamp


def _check_guard(guard):
    """Call the caller's cooperative guard; never leak its error details."""
    if guard is not None:
        try:
            guard()
        except Exception:
            raise ScanError("guard_stopped") from None


def _entry_names(root, max_entries, *, guard=None):
    """Bounded independent enumeration, not only cached directory mtime.

    Names are frozen before report reads. Re-enumeration detects additions
    and deletions even when Windows directory metadata stays unchanged.
    Same-name replacement remains covered by the per-file identity guard
    during the read; cooperative quiescence is still required.
    """
    names = []
    with os.scandir(root) as listing:
        for entry in listing:
            _check_guard(guard)
            if len(names) >= max_entries:
                raise ScanError("entry_limit")
            names.append(entry.name)
    _check_guard(guard)
    if len(set(names)) != len(names):
        raise ScanError("directory_changed")
    return tuple(names)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("nonfinite JSON constant")


def _float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("nonfinite JSON number")
    return number


def _stamp(value):
    if type(value) in (int, float):
        if type(value) is float and not math.isfinite(value):
            raise ValueError("nonfinite timestamp")
        return dt.datetime.fromtimestamp(value, dt.timezone.utc)
    if type(value) is not str:
        raise ValueError("invalid timestamp type")
    stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("timezone required")
    return stamp.astimezone(dt.timezone.utc)


def _read_report(path, before, limit):
    if not _plain(before) or not stat.S_ISREG(before.st_mode):
        raise ScanError("nonregular_report")
    if before.st_size > limit:
        raise ScanError("byte_limit")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    # The file is expected regular; avoid blocking on a swapped POSIX FIFO.
    flags |= getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        opened = os.fstat(f.fileno())
        if not stat.S_ISREG(opened.st_mode) or _identity(opened) != _identity(before):
            raise ScanError("report_changed")
        payload = f.read(limit + 1)
        if len(payload) > limit:
            raise ScanError("byte_limit")
        if _identity(os.fstat(f.fileno())) != _identity(before):
            raise ScanError("report_changed")
    after = path.lstat()
    if not _plain(after) or _identity(after) != _identity(before) or len(payload) != before.st_size:
        raise ScanError("report_changed")
    return payload


def _score_counts(group):
    """Validate feasibility of supplied counts under paired binary scoring.

    A regression is a baseline-correct, candidate-incorrect example.
    Missing/null fields remain unknown; do not impute zero. This is a
    necessary consistency check, not evidence of a shared/frozen holdout.
    """
    total, baseline, candidate, regressions = values = tuple(
        group.get(key) for key in ("total", "baseline", "candidate", "regressions"))
    if any(v is not None and (type(v) is not int or v < 0) for v in values):
        raise ValueError("invalid score count")
    if total is not None and any(v is not None and v > total for v in values[1:]):
        raise ValueError("score count exceeds total")
    if regressions is not None:
        if baseline is not None and regressions > baseline:
            raise ValueError("impossible paired score")
        if total is not None and candidate is not None and regressions > total-candidate:
            raise ValueError("impossible paired score")
        if baseline is not None and candidate is not None and regressions < baseline-candidate:
            raise ValueError("impossible paired score")
    return values


SCORE_KEYS = ("total", "baseline", "candidate", "regressions")
SCORE_SPLITS = ("validation", "test")


class _ScoreCoverage:
    """Bounded joint field presence per split (16 masks, four sums).

    These are *report* counts, not unique examples or model comparisons.
    Complete-report sums only include records supplying ALL four counts.
    Even complete counts do not prove compatible holdouts/model identity.
    """
    def __init__(self):
        self.masks = {split: collections.Counter() for split in SCORE_SPLITS}
        self.complete = {split: collections.Counter() for split in SCORE_SPLITS}

    def add(self, split, values):
        mask = "".join("0" if value is None else "1" for value in values)
        self.masks[split][mask] += 1
        if mask == "1111":
            for key, value in zip(SCORE_KEYS, values):
                self.complete[split][key] += value

    def result(self):
        result = {}
        for split in SCORE_SPLITS:
            masks = self.masks[split]
            count = masks["1111"]
            result[split] = {
                "reports_by_mask": dict(masks),
                "complete_reports": count,
                "complete_report_sums": dict(self.complete[split]) if count else None,
                "all_reports_complete": count > 0 and count == sum(masks.values()),
            }
        return result


def _record(obj, name, payload, scores, domains, coverage=None):
    domain = obj["domain"]
    if type(domain) is not str or not domain:
        raise ValueError("domain required")
    for key in ("train_presentations", "optimizer_updates"):
        value = obj.get(key)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("invalid count")
    for key in ("accepted_experimental", "adapter_saved", "promoted"):
        value = obj.get(key)
        if value is not None and type(value) is not bool:
            raise ValueError("invalid flag")
    score_groups = obj.get("scores", {})
    if not isinstance(score_groups, dict):
        raise ValueError("invalid scores")
    for split in SCORE_SPLITS:
        group = score_groups.get(split, {})
        if not isinstance(group, dict):
            raise ValueError("invalid score group")
        values = _score_counts(group)
        if coverage is not None:
            coverage.add(split, values)
        for key, value in zip(SCORE_KEYS, values):
            if value is not None:
                scores[f"{split}_{key}"] += value
    domains[domain] += 1
    row = {k: obj.get(k) for k in (
        "observed_at", "domain", "evaluation_scope", "train_presentations",
        "optimizer_updates", "accepted_experimental", "adapter_saved", "promoted",
        "batch_split_sha256")}
    row.update(run=name, report_sha256=hashlib.sha256(payload).hexdigest())
    return row


# Already-validated record rows from the same closed-hour scan.
# SHA-256 equality identifies repeated payload fingerprints, not jobs.
_REPEAT_COUNTS = ("train_presentations", "optimizer_updates")
_REPEAT_FLAGS = ("accepted_experimental", "adapter_saved", "promoted")


def _payload_repetition(rows):
    """Report exact repeated payload fingerprints without deduplicating records.

    Use the original payload hash, not batch, model or example identity.
    One representative per fingerprint is excluded from the repeat subtotal;
    that subtotal is descriptive and is NOT a correction of training counters.
    Missing/unknown fields are not inferred. No additional report reads or
    output of individual hashes/names. Memory bounded by scan entry limit.
    """
    groups = {}
    for row in rows:
        digest = row["report_sha256"]
        if digest in groups:
            groups[digest][1] += 1
        else:
            groups[digest] = [row, 1]

    fields = {key: {"known_occurrences": 0, "sum": None}
              for key in _REPEAT_COUNTS}
    fields.update({key: {"known_occurrences": 0, "true_occurrences": None}
                   for key in _REPEAT_FLAGS})
    repeated_groups = records_in_repeated_groups = repeat_occurrences = 0
    for row, count in groups.values():
        if count == 1:
            continue
        extra = count-1
        repeated_groups += 1
        records_in_repeated_groups += count
        repeat_occurrences += extra
        for key in _REPEAT_COUNTS + _REPEAT_FLAGS:
            value = row[key]
            if value is None:
                continue
            field = fields[key]
            metric = "sum" if key in _REPEAT_COUNTS else "true_occurrences"
            field["known_occurrences"] += extra
            field[metric] = (field[metric] or 0) + extra*value

    return {"report_records": len(rows),
            "distinct_payload_sha256": len(groups),
            "repeated_hash_groups": repeated_groups,
            "records_in_repeated_groups": records_in_repeated_groups,
            "repeat_occurrences": repeat_occurrences,
            "repeat_occurrence_fields": fields}


def scan_hour(runs, start, end, *, max_entries=20_000, max_report_bytes=4*1024*1024,
              max_total_bytes=512*1024*1024, include_score_coverage=False,
              include_payload_repetition=False, guard=None):
    """Select by recorded event time, never mtime. Return only after full scan.

    Every immediate child consumes an entry budget. All report bytes, even
    outside the hour, consume a byte budget. Missing reports are counted as
    unfinished, not assumed zero training. Distinct directory names are
    distinct run records; no claim of deduplicated examples or updates.
    Invalid timestamp/JSON, I/O, link, mutation, or limit aborts the scan.
    Opt-in score_coverage reports masks in SCORE_KEYS order and sums only
    jointly complete tuples; neither raw nor complete sums are evidence of
    comparable model/holdout identity. Opt-in payload_repetition describes repeated
    report SHA-256 fingerprints and extra-occurrence fields, not logical
    training/job deduplication. Default output is unchanged.
    Optional guard is a caller-owned callable that raises to stop. Checked
    before I/O, during both enumerations, between report reads, and before
    return. A refusal aborts the whole operation; no partial counters.
    Synchronous I/O/JSON parsing cannot be preempted by this callback.
    """
    if (not isinstance(start, dt.datetime) or not isinstance(end, dt.datetime)
            or start.utcoffset() != dt.timedelta(0) or end.utcoffset() != dt.timedelta(0)
            or start.minute or start.second or start.microsecond
            or end-start != dt.timedelta(hours=1)):
        raise ValueError("one UTC-aligned hour required")
    if any(type(n) is not int or n <= 0 for n in
           (max_entries, max_report_bytes, max_total_bytes)):
        raise ValueError("positive integer limits required")
    if type(include_score_coverage) is not bool:
        raise ValueError("boolean score coverage option required")
    if type(include_payload_repetition) is not bool:
        raise ValueError("boolean payload repetition option required")
    if guard is not None and not callable(guard):
        raise ValueError("callable guard required")
    _check_guard(guard)
    coverage = _ScoreCoverage() if include_score_coverage else None
    reports = []
    scores = collections.Counter()
    domains = collections.Counter()
    entries = scanned = unfinished = total_bytes = 0
    try:
        root_before = runs.lstat()
        if not _plain(root_before) or not stat.S_ISDIR(root_before.st_mode):
            raise ScanError("nonregular_root")
        names = _entry_names(runs, max_entries, guard=guard)
        for name in names:
            _check_guard(guard)
            child = runs / name
            entries += 1
            if entries > max_entries:
                raise ScanError("entry_limit")
            child_before = child.lstat()
            if not _plain(child_before):
                raise ScanError("linked_entry")
            if not stat.S_ISDIR(child_before.st_mode):
                continue
            path = child / "report.json"
            try:
                before = path.lstat()
            except FileNotFoundError:
                unfinished += 1
            else:
                remaining = min(max_report_bytes, max_total_bytes-total_bytes)
                payload = _read_report(path, before, remaining)
                _check_guard(guard)
                scanned += 1
                total_bytes += len(payload)
                obj = json.loads(payload, object_pairs_hook=_pairs,
                                 parse_constant=_invalid_constant, parse_float=_float)
                if type(obj) is not dict:
                    raise ValueError("report must be object")
                value = obj["observed_at"]
                timestamp = _stamp(value)
                # datetime rounds epoch floats to microseconds. For membership
                # use the original epoch value at the exact hour boundary.
                inside = (start.timestamp() <= value < end.timestamp()
                          if type(value) in (int, float) else start <= timestamp < end)
                if inside:
                    reports.append((timestamp, child.name,
                                    _record(obj, child.name, payload, scores, domains, coverage)))
            child_after = child.lstat()
            if not _plain(child_after) or _identity(child_after) != _identity(child_before):
                raise ScanError("directory_changed")
        final_names = _entry_names(runs, max_entries, guard=guard)
        root_after = runs.lstat()
        if (set(final_names) != set(names) or not _plain(root_after)
                or _identity(root_after) != _identity(root_before)):
            raise ScanError("directory_changed")
    except ScanError:
        raise
    except OSError:
        raise ScanError("io_error") from None
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        raise ScanError("invalid_report") from None

    _check_guard(guard)
    reports.sort(key=lambda r: (r[0], r[1]))
    rows = [r[2] for r in reports]
    windows = {
        "reports": len(rows),
        "presentations": sum(x["train_presentations"] or 0 for x in rows),
        "optimizer_updates": sum(x["optimizer_updates"] or 0 for x in rows),
        "accepted": sum(x["accepted_experimental"] is True for x in rows),
        "saved": sum(x["adapter_saved"] is True for x in rows),
        "promoted": sum(x["promoted"] is True for x in rows),
    }
    result = {"reports": rows, "windows": windows, "domains": dict(domains),
            "scores": dict(scores), "errors": 0, "unfinished": unfinished,
            "scanned_reports": scanned, "scanned_bytes": total_bytes,
            "entries": entries, "scan_completed": True}
    if coverage is not None:
        result["score_coverage"] = coverage.result()
    if include_payload_repetition:
        result["payload_repetition"] = _payload_repetition(rows)
    _check_guard(guard)
    return result
