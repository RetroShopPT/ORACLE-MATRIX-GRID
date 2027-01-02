"""Offline overlap replay, never a lease probe, dispatcher or scheduler.

Intervals are inferred from completed report timestamps and durations: they are
an incomplete proxy for busy time, not measured lease ownership. Uncovered
points mean "no overlap seen", not "lease available".
"""
from bisect import bisect_right
from math import isfinite

OFFSETS = (0, 10, 20, 30, 40, 50, 60)
PADDING = (0, 2, 5)
SLOT = 300


def number(value):
    return type(value) in (float, int) and isfinite(value)


def intervals(reports, padding):
    """Merge a bounded retrospective trace; closed intervals, no double count."""
    if not number(padding) or padding < 0:
        raise ValueError("invalid padding")
    spans = []
    for end, duration in reports:
        if not number(end) or not number(duration) or not 0 < duration <= 900:
            raise ValueError("invalid report interval")
        spans.append((end - duration - padding, end + padding))
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def overlaps(merged, when):
    starts = [a for a, _ in merged]
    i = bisect_right(starts, when) - 1
    return i >= 0 and when <= merged[i][1]


def score(rows, merged, offset):
    """Rows are (slot, integer observation timestamp, observed lock denial).

    Only rows proven to have attempted the shared worker path may be included.
    Delay crossing slot boundary is invalid; never drop difficult rows.
    """
    if offset not in OFFSETS:
        raise ValueError("unsupported offset")
    n = hit = denied = denied_hit = success_hit = outside = 0
    visited = set()
    for slot, stamp, denial in rows:
        if type(slot) is not int or type(stamp) is not int or type(denial) is not bool:
            raise ValueError("invalid cycle evidence")
        if stamp // SLOT != slot or slot in visited:
            raise ValueError("duplicate or misaligned slot")
        visited.add(slot)
        n += 1
        denied += denial
        if (stamp + offset) // SLOT != slot:
            outside += 1
            continue
        overlap = overlaps(merged, stamp + offset)
        hit += overlap
        denied_hit += overlap and denial
        success_hit += overlap and not denial
    return dict(rows=n, overlaps=hit, no_observed_overlap=n-hit-outside,
                outside_slot=outside, actual_baseline_denials=denied,
                baseline_denial_rows_overlapped=denied_hit,
                baseline_success_rows_overlapped=success_hit)


def replay(calibration, heldout, reports, split_slot):
    """Select one fixed offset on calibration only; compare untouched later rows.

    Primary selection uses a 2-second padding. 0 and 5 second sensitivity are
    frozen, not alternate opportunities to select the best heldout offset.
    """
    if not calibration or not heldout:
        raise ValueError("both periods required")
    if type(split_slot) is not int or not (max(r[0] for r in calibration) < split_slot <= min(r[0] for r in heldout)):
        raise ValueError("periods overlap or are out of order")
    # Never use reports ending in the heldout period to select the offset.
    calibration_reports = [r for r in reports if r[0] < split_slot * SLOT]
    merged = intervals(calibration_reports, 2)
    cal = {d: score(calibration, merged, d) for d in OFFSETS}
    eligible = [d for d in OFFSETS if not cal[d]["outside_slot"]]
    if not eligible:
        raise ValueError("no eligible offset")
    selected = min(eligible, key=lambda d: (cal[d]["overlaps"], d))
    sensitivity = {}
    for p in PADDING:
        spans = intervals(reports, p)
        cal_spans = intervals(calibration_reports, p)
        sensitivity[str(p)] = {
            "calibration_baseline": score(calibration, cal_spans, 0),
            "calibration_candidate": score(calibration, cal_spans, selected),
            "heldout_baseline": score(heldout, spans, 0),
            "heldout_candidate": score(heldout, spans, selected),
        }
    return dict(selected_offset_seconds=selected, calibration_offsets=cal,
                sensitivity=sensitivity, report_count=len(reports),
                calibration_report_count=len(calibration_reports),
                interpretation="inferred report overlap only; not lease availability or runtime throughput")
