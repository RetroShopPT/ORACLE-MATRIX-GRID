"""Read-only exposure counts for a verified but potentially unanchored lineage.

Only the strict verifier may participate in evaluation admission. This
function returns aggregate observations, neither holdout rows nor a
clearance decision. The caller supplies a trusted fingerprinted regenerator.
"""
from multigeneration import diagnose_chain, read_pinned_report
from lineage import verified_dir
from commutative_carry_overlap import canonical, compare
from carry_quota import capacity
from carry_sources import audit_sources, checked_snapshot

SPLITS = {"train": 80, "validation": 10, "test": 10}

def diagnose_exposure(runs, candidate, expected_sha, revision, previous,
                      regenerate, operand_key, *, limit=32, additional_sources=None):
    walk = diagnose_chain(runs, candidate, expected_sha, revision, previous,
                          limit)
    totals = {s: [] for s in SPLITS}
    current = None
    for item in reversed(walk["chain"]):
        report = read_pinned_report(verified_dir(runs, item["run"]) /
                                    "report.json", item["report_sha256"])
        data = regenerate(report)
        if set(data) != set(SPLITS) or any(
                len(data[s]) != n for s, n in SPLITS.items()):
            raise ValueError("unexpected lineage split size")
        current = {s: [operand_key(row) for row in data[s]] for s in SPLITS}
        if any(k is None for rows in current.values() for k in rows):
            raise ValueError("unknown lineage projection")
        for split, keys in current.items():
            totals[split].extend(keys)
    quota = capacity(key for split in totals.values() for key in split)
    universe = sum(c["universe"] for c in quota["strata"].values())
    covered = quota["canonical_distinct"]
    result = {
        "status": walk["status"],
        "independent_root_matched": walk["independent_root_matched"],
        "root": walk["root"],
        "root_report_sha256": walk["chain"][-1]["report_sha256"],
        "root_adapter_sha256": walk["chain"][-1]["artifacts"]["adapter_model.safetensors"],
        "generations": len(walk["chain"]),
        "split_presentations": {s: len(v) for s, v in totals.items()},
        "unique_ordered_train": len(set(totals["train"])),
        "unique_canonical_train": len({canonical(k) for k in totals["train"]}),
        "current": {s: compare(totals["train"], current[s])
                    for s in ("validation", "test")},
        "carry_capacity_known_lineage_all_splits": dict(
            universe=universe, covered=covered, remaining=universe - covered),
        "carry_quota_known_lineage_all_splits": quota,
        "evaluation_admitted": False, "model_evaluated": False,
        "training": False, "promoted": False,
    }
    if additional_sources is not None:
        result["carry_sources"] = audit_sources(
            (key for split in totals.values() for key in split), additional_sources)
    return result


def diagnose_pinned_exposure(runs, candidate, expected_sha, revision, previous,
                             regenerate, operand_key, *, additional_sources,
                             expected, limit=32):
    """Reject missing, unknown or changed external projections before walking."""
    snapshot = checked_snapshot(additional_sources, expected)
    result = diagnose_exposure(runs, candidate, expected_sha, revision, previous,
                               regenerate, operand_key, limit=limit,
                               additional_sources=snapshot)
    result["carry_sources"]["external_projection_pins_matched"] = True
    return result
