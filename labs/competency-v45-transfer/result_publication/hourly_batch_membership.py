"""Experimental shared traversal for recovery of multiple closed hours.

The existing single-hour module remains unchanged. Reuse its strict read
and validation primitives; preserve all guards and require a trusted,
quiescent tree. No publication, scheduling, or active-driver integration.
"""
import bisect
import collections
import datetime as dt
import json
import os
import stat

from hourly_membership import (ScanError, scan_hour, _plain, _identity,
    _read_report, _entry_names, _check_guard, _pairs, _invalid_constant, _float, _stamp, _record, _ScoreCoverage, _payload_repetition)


def scan_hours(runs, starts, *, max_entries=20_000, max_report_bytes=4*1024*1024,
               max_total_bytes=512*1024*1024, include_score_coverage=False,
               include_payload_repetition=False, guard=None):
    """Reconstruct up to 24 distinct UTC hours from ONE bounded traversal.

    Return a dict keyed by each selected UTC start (chronological order).
    Each value equals the corresponding scan_hour result on a quiescent
    tree. Its scan metadata refers to the same shared traversal; do not sum
    scanned_reports/bytes/entries/unfinished across hours. Counts of report
    records are per hour, not unique training examples. No writes or snapshot
    guarantee. Invalid data in any requested hour, invalid timestamp/JSON
    anywhere, I/O, link, mutation or limit raises without returning any result.
    The input may contain gaps; timestamps in gaps are not selected.
    Opt-in score_coverage has the same contract as scan_hour; counts are
    hour-local, not shared traversal metadata or comparable model scores.
    Opt-in payload_repetition is also hour-local and never removes records;
    same fingerprint is not evidence that two jobs are the same.
    Optional guard cooperatively stops the entire scan, including the
    one-hour delegated path; no partial counters are returned.
    """
    if type(starts) not in (tuple, list) or not 1 <= len(starts) <= 24:
        raise ValueError("one to 24 UTC-aligned starts required")
    hours = tuple(starts)
    if any(not isinstance(h, dt.datetime) or h.utcoffset() != dt.timedelta(0)
           or h.minute or h.second or h.microsecond for h in hours):
        raise ValueError("UTC-aligned starts required")
    # An offset-zero civil timezone may change offset during the next hour.
    # Normalize before doing interval arithmetic or creating dictionary keys.
    hours = tuple(h.astimezone(dt.timezone.utc) for h in hours)
    if len(set(hours)) != len(hours):
        raise ValueError("duplicate hour")
    hours = tuple(sorted(hours))
    try:
        # Keep the actual input timestamps; numeric memberships use original
        # epoch values, not the microsecond-rounded datetime.
        ends = tuple(h + dt.timedelta(hours=1) for h in hours)
        epoch_starts = tuple(h.timestamp() for h in hours)
        epoch_ends = tuple(h.timestamp() for h in ends)
    except (OverflowError, OSError, ValueError):
        raise ValueError("hour outside supported range") from None
    if any(type(n) is not int or n <= 0 for n in
           (max_entries, max_report_bytes, max_total_bytes)):
        raise ValueError("positive integer limits required")
    if type(include_score_coverage) is not bool:
        raise ValueError("boolean score coverage option required")
    if type(include_payload_repetition) is not bool:
        raise ValueError("boolean payload repetition option required")
    if guard is not None and not callable(guard):
        raise ValueError("callable guard required")
    # For one hour delegate to the same guarded single-hour path.
    if len(hours) == 1:
        return {hours[0]: scan_hour(runs, hours[0], ends[0],
            max_entries=max_entries, max_report_bytes=max_report_bytes,
            max_total_bytes=max_total_bytes, include_score_coverage=include_score_coverage,
            include_payload_repetition=include_payload_repetition, guard=guard)}
    _check_guard(guard)
    reports = {h: [] for h in hours}
    coverage = {h: _ScoreCoverage() if include_score_coverage else None for h in hours}
    scores = {h: collections.Counter() for h in hours}
    domains = {h: collections.Counter() for h in hours}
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
                # Select from sorted disjoint intervals; numeric
                # values keep their original submicrosecond boundary.
                if type(value) in (int, float):
                    i = bisect.bisect_right(epoch_starts, value) - 1
                    hour = hours[i] if i >= 0 and value < epoch_ends[i] else None
                else:
                    hour = timestamp.replace(minute=0, second=0, microsecond=0)
                    if hour not in reports:
                        hour = None
                if hour is not None:
                    reports[hour].append((timestamp, child.name,
                        _record(obj, child.name, payload, scores[hour], domains[hour], coverage[hour])))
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
    results = {}
    for hour in hours:
        _check_guard(guard)
        reports[hour].sort(key=lambda r: (r[0], r[1]))
        rows = [r[2] for r in reports[hour]]
        windows = {
            "reports": len(rows),
            "presentations": sum(x["train_presentations"] or 0 for x in rows),
            "optimizer_updates": sum(x["optimizer_updates"] or 0 for x in rows),
            "accepted": sum(x["accepted_experimental"] is True for x in rows),
            "saved": sum(x["adapter_saved"] is True for x in rows),
            "promoted": sum(x["promoted"] is True for x in rows),
        }
        results[hour] = {"reports": rows, "windows": windows,
            "domains": dict(domains[hour]), "scores": dict(scores[hour]),
            "errors": 0, "unfinished": unfinished, "scanned_reports": scanned,
            "scanned_bytes": total_bytes, "entries": entries, "scan_completed": True}
        if coverage[hour] is not None:
            results[hour]["score_coverage"] = coverage[hour].result()
        if include_payload_repetition:
            results[hour]["payload_repetition"] = _payload_repetition(rows)
    _check_guard(guard)
    return results
