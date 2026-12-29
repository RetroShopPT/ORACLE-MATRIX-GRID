"""Aggregate fixed-bank collision diagnostic; never emits rows or split assignments."""
from collections import Counter
from legacy_field_projection import projection


def _count(rows):
    keys = Counter()
    ignored = 0
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid row")
        if row.get("domain") != "m68k" or row.get("family") != "field":
            ignored += 1
            continue
        key = projection(row)
        if key is None:
            raise ValueError("unverified field")
        keys[key] += 1
    return keys, ignored


def _strata(keys):
    """Report only width-band counts, never effective operand keys."""
    counts = dict.fromkeys(("1-4", "5-8", "9-16", "17-32"), 0)
    for _, _, hi, lo, _ in keys:
        width = hi - lo + 1
        counts["1-4" if width <= 4 else "5-8" if width <= 8
               else "9-16" if width <= 16 else "17-32"] += 1
    return counts


def diagnostic(reference_rows, candidate_rows):
    """Compare unfiltered candidate with reference-exclusive effective groups.

    This is conditional on the supplied banks and the field projection only,
    not proof of train exposure, full-corpus separation, or holdout clearance.
    """
    ref, ref_ignored = _count(reference_rows)
    cand, cand_ignored = _count(candidate_rows)
    shared = ref.keys() & cand.keys()
    exclusive = cand.keys() - ref.keys()
    candidate_rows_total = sum(cand.values())
    colliding_rows = sum(cand[k] for k in shared)
    exclusive_rows = sum(cand[k] for k in exclusive)
    return {
        "reference_field_rows": sum(ref.values()),
        "reference_distinct": len(ref),
        "reference_other_rows": ref_ignored,
        "candidate_field_rows": candidate_rows_total,
        "candidate_distinct": len(cand),
        "candidate_other_rows": cand_ignored,
        "baseline_shared_keys": len(shared),
        "baseline_colliding_rows": colliding_rows,
        "candidate_exclusive_rows": exclusive_rows,
        "candidate_exclusive_distinct": len(exclusive),
        "candidate_exclusive_redundant_rows": exclusive_rows-len(exclusive),
        "candidate_exclusive_width_bands": _strata(exclusive),
        "post_filter_shared_keys": len(exclusive & ref.keys()),
        "candidate_rows_accounted": colliding_rows+exclusive_rows == candidate_rows_total,
        "scope": "provided_field_rows_only",
        "full_corpus_clearance": False,
        "evaluation_admitted": False,
        "training": False,
    }
