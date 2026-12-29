"""Offline UBFIZ comparison. No split files, model calls or admission."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

from arm64_ubfiz import SPLITS, audit, parse, practice_alias, projection


def digest(data):
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    return sha256(raw).hexdigest()


def partition_block(block):
    """Preserve the bank order used for the complete batch fingerprint."""
    if len(block) != 100 or any(r.get("domain") != "arm64" for r in block):
        raise ValueError("invalid block")
    parts = {s: [r for r in block if r["split"] == s] for s in SPLITS}
    if ([len(parts[s]) for s in SPLITS] != [80, 10, 10]
            or len({r["id"] for r in block}) != 100):
        raise ValueError("invalid partition")
    return parts


def verified_batch(report, block, bank_sha, revision):
    """Match one pinned v42 report to an ordered block of the pinned bank."""
    if (report.get("domain") != "arm64" or report.get("evaluation_scope") != "v42_project_traces"
            or report.get("bank_sha256") != bank_sha or report.get("revision") != revision
            or report.get("practice_replay_ids") != []):
        raise ValueError("unverified report")
    shard = report.get("continuous_shard")
    if (type(shard) is not int or shard < 0 or report.get("train_shards") != [shard]
            or type(report["train_shards"][0]) is not int
            or type(report.get("train")) is not int or type(report.get("train_presentations")) is not int
            or type(report.get("optimizer_updates")) is not int or report["optimizer_updates"] <= 0
            or report.get("train") != 80 or report.get("train_presentations") != 80):
        raise ValueError("unsupported training history")
    parts = partition_block(block)
    hashes = {s: digest(sorted(r["id"] for r in part)) for s, part in parts.items()}
    if report.get("batch_split_sha256") != hashes or report.get("batch_sha256") != digest(parts):
        raise ValueError("report fingerprint mismatch")
    return parts


def _keys(rows):
    keys = [projection(r) for r in rows]
    if None in keys:
        raise ValueError("unverified UBFIZ")
    return set(keys)


def _replace(rows, blocked, seed):
    """Reserve new groups, retaining field geometry and unused source bits."""
    used = defaultdict(set)
    for _, _, lo, width, value in blocked:
        used[lo, width].add(value)
    result = []
    for r in rows:
        if r["split"] == "train":
            result.append(r)
            continue
        x, lo, width = parse(r)
        size = 1 << width
        taken = used[lo, width]
        if len(taken) >= size:
            raise ValueError("insufficient effective groups")
        # Odd stride visits every residue modulo 2**width.
        tag = bytes.fromhex(digest([seed, lo, width, r["split"], len(result)]))
        value = int.from_bytes(tag[:4], "big") % size
        stride = int.from_bytes(tag[4:8], "big") | 1
        while value in taken:
            value = (value + stride) % size
        taken.add(value)
        source = x - x % size + value
        result.append(dict(domain="arm64", family="arm64_native", split=r["split"],
                           prompt=f"ARM64: W0={source}. UBFIZ W1,W0,#{lo},#{width}. Unsigned W1?",
                           answer=str(value << lo)))
    return result


def compare(rows, batches, practice, seed, independent):
    """Caller supplies fixed bank order and verified batches. Return aggregates only."""
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("invalid seed")
    rows, practice = list(rows), list(practice)
    counts = Counter(r["split"] for r in rows)
    if set(counts) != set(SPLITS):
        raise ValueError("incomplete split")
    bank = _keys(rows)
    observed = {s: set() for s in SPLITS}
    reports = 0
    for parts in batches:
        reports += 1
        if set(parts) != set(SPLITS):
            raise ValueError("incomplete batch")
        for s in SPLITS:
            # Validate and project the same rows even for one-shot readers.
            part = tuple(parts[s])
            if any(r["split"] != s for r in part):
                raise ValueError("misplaced history")
            observed[s].update(_keys(r for r in part if r.get("family") == "arm64_native"))
    if not reports:
        raise ValueError("missing exposure evidence")
    prior = set.union(*observed.values())
    aliases = set(map(practice_alias, practice)) - {None}
    blocked = bank | prior | aliases

    def measure(data):
        metrics = audit(data, lambda r: None, independent, practice=practice)
        support = {s: _keys(r for r in data if r["split"] == s) for s in SPLITS}
        val, test = support["validation"], support["test"]
        exclusive = test - support["train"] - val
        return dict(overlap=metrics["effective"], checked=metrics["independently_checked"],
                    validation_test_shared=len(val & test),
                    validation_groups=len(val), test_groups=len(test),
                    test_in_observed_training=len(test & observed["train"]),
                    test_in_observed_evaluation=len(test & (observed["validation"] | observed["test"])),
                    exclusive_test_in_observed_evaluation=len(exclusive & (observed["validation"] | observed["test"])),
                    evaluation_in_blocked=len((val | test) & blocked),
                    geometry_sha256=digest([[r["split"], *parse(r)[1:]] for r in data]),
                    split_sha256={s: digest(sorted(support[s])) for s in SPLITS})

    baseline = measure(rows)
    candidate = measure(_replace(rows, blocked, seed))
    if (candidate["geometry_sha256"] != baseline["geometry_sha256"]
            or candidate["split_sha256"]["train"] != baseline["split_sha256"]["train"]
            or candidate["evaluation_in_blocked"] or candidate["validation_test_shared"]
            or candidate["validation_groups"] != counts["validation"]
            or candidate["test_groups"] != counts["test"]):
        raise ValueError("group invariant")
    return dict(baseline=baseline, candidate=candidate, reports=reports,
                observed_groups={s: len(v) for s, v in observed.items()},
                bank_groups=len(bank), practice_unprojected=sum(practice_alias(p) is None for p in practice),
                training=False, evaluation_admitted=False, model_evaluated=False,
                full_corpus_clearance=False, lineage_verified=False)
