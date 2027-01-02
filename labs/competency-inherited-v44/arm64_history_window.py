"""Read-only, contiguous extension of a pinned UBFIZ diagnostic."""
from hashlib import sha256
import json
import re

from arm64_group_holdout import compare, digest, partition_block, verified_batch


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate report key")
        result[key] = value
    return result


def _invalid(_):
    raise ValueError("invalid number")


def extend_history(records, first, previous, blocks, bank_pins, revision, practice, independent):
    """records yields (run number, raw report bytes), oldest first.

    Caller pins previous receipt, bank bytes and practice before calling.
    blocks contains the ordered ARM64 slices of those banks, indexed by
    (generation, shard). Only aggregate counts and digests leave this routine.
    """
    window = previous["history_window"]
    start, last = window["first"], window["last"]
    if (previous.get("status") != "verified_diagnostic_only"
            or any(type(i) is not int for i in (first, start, last))
            or not 1 <= first < start <= last or window["missing"] != []
            or not window["matched"] or not revision or not bank_pins):
        raise ValueError("invalid anchor")
    seen = set()
    hashes = []
    matched = []
    batches = []
    recent = []
    distinct = set()
    bound_blocks = set()
    skipped = {}
    for run, raw in records:
        if type(run) is not int or run != first + len(hashes) or run > last:
            raise ValueError("non-contiguous run")
        if type(raw) is not bytes or not 0 < len(raw) < 2**21:
            raise ValueError("invalid report size")
        fingerprint = sha256(raw).hexdigest()
        hashes.append([run, fingerprint])
        report = json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid)
        if not isinstance(report, dict) or any(
                type(report.get(key)) is not str or not re.fullmatch(r"[a-z0-9_]+", report[key])
                for key in ("domain", "evaluation_scope")):
            raise ValueError("unclassified report")
        identity = digest(report)
        if identity in seen:
            raise ValueError("duplicate report")
        seen.add(identity)
        if report["domain"] != "arm64" or report["evaluation_scope"] != "v42_project_traces":
            # Labels alone must not hide a complete batch from a pinned
            # ARM64 bank. Keep the first occurrence of each fingerprint.
            batch = report.get("batch_sha256")
            if batch is not None:
                if type(batch) is not str or not re.fullmatch(r"[a-fA-F0-9]{64}", batch):
                    raise ValueError(f"invalid batch fingerprint at run {run}")
                skipped.setdefault(batch.lower(), run)
            continue
        generation = report.get("curriculum_generation")
        shard = report.get("continuous_shard")
        if (type(generation) is not int or type(shard) is not int
                or generation not in bank_pins or (generation, shard) not in blocks):
            raise ValueError("unbound block")
        block = blocks[generation, shard]
        if any(row.get("id") != f"v42-{generation}-{shard * 100 + j}"
               for j, row in enumerate(block)):
            raise ValueError("wrong block offsets")
        parts = verified_batch(report, block, bank_pins[generation], revision)
        bound_blocks.add((generation, shard))
        batches.append(parts)
        distinct.add(report["batch_sha256"])
        if run >= start:
            recent.append(parts)
            matched.append([run, fingerprint])

    if len(hashes) != last - first + 1 or matched != window["matched"]:
        raise ValueError("incomplete or changed window")

    if skipped:
        # verified_batch has already checked the complete digest of every
        # bound block. Hash only the remaining blocks, including those
        # whose only occurrence may be hidden by the wrong classification.
        known = distinct.copy()
        for key, block in blocks.items():
            if key not in bound_blocks:
                known.add(digest(partition_block(block)))
        conflict = next((run for batch, run in skipped.items() if batch in known), None)
        if conflict is not None:
            raise ValueError(f"batch classification conflict at run {conflict}")

    # Reconstruct the original arm before checking any wider-scope result.
    rows = [r for key in sorted(blocks) for r in blocks[key] if r["family"] == "arm64_native"]
    practice = tuple(practice)

    def measure(history):
        return compare(rows, history, practice, previous["seed"], independent)

    reference = measure(recent)
    if digest(reference) != digest(previous["paired"]):
        raise ValueError("reference mismatch")
    expanded = measure(batches)
    for arm in ("baseline", "candidate"):
        for key in ("geometry_sha256", "split_sha256"):
            if reference[arm][key] != expanded[arm][key]:
                raise ValueError("changed evaluation")
    return dict(first=first, last=last, scanned=len(hashes), manifest_sha256=digest(hashes),
                distinct_batches=len(distinct), repeated_batches=len(batches)-len(distinct),
                previous_reports=len(recent), paired=expanded, lineage_verified=False,
                evaluation_admitted=False, model_evaluated=False, training=False)
