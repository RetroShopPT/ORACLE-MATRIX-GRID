"""Experimental, read-only M68K v44 ancestry and exclusion audit.

The original one-parent verifier remains unchanged. This module never loads
a model, modifies an adapter, selects training data, or admits a candidate.
"""
import hashlib
import json
from pathlib import Path

from lineage import artifact_hashes, precondition, verified_dir


def read_pinned_report(path, expected):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("invalid report")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("report fingerprint mismatch")
    row = json.loads(raw)
    if not isinstance(row, dict):
        raise ValueError("invalid report object")
    return row


def _walk(runs, candidate, expected_sha, revision, limit=32, *, evaluation_scope="v44_m68k"):
    """Verify recorded ancestry, without conflating it with an evaluation."""
    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError("invalid ancestry depth limit")
    chain, seen, shards = [], set(), set()
    name, expected, parent_artifacts = candidate, expected_sha, None
    scope = None
    for _ in range(limit):
        path = verified_dir(runs, name)
        if name in seen:
            raise ValueError("cyclic lineage")
        seen.add(name)
        row = read_pinned_report(path / "report.json", expected)
        precondition(row, revision, evaluation_scope)
        current_scope = tuple(row.get(k) for k in (
            "model", "curriculum_generation", "bank_sha256"))
        if any(v is None for v in current_scope) or (
                scope is not None and current_scope != scope):
            raise ValueError("model or curriculum mismatch")
        scope = current_scope
        shard = row.get("continuous_shard")
        if type(shard) is not int or shard < 0 or shard in shards:
            raise ValueError("invalid or reused training shard")
        shards.add(shard)
        artifacts = artifact_hashes(path)
        if parent_artifacts is not None and artifacts != parent_artifacts:
            raise ValueError("parent artifact mismatch")
        chain.append(dict(run=name, report_sha256=expected, shard=shard,
                          artifacts=artifacts))
        lin = row.get("lineage")
        if row.get("prior_experimental") is False:
            if len(chain) < 2:
                raise ValueError("inherited candidate required")
            if lin is not None and not (
                    isinstance(lin, dict) and type(lin.get("schema")) is int
                    and lin["schema"] == 1 and lin.get("mode") == "fresh"
                    and "parent" in lin and lin["parent"] is None
                    and lin.get("artifacts") == artifacts):
                raise ValueError("invalid fresh lineage")
            return dict(candidate=candidate, root=name, revision=revision,
                        chain=chain, explicit_fresh_record=lin is not None)
        if not (row.get("prior_experimental") is True
                and isinstance(lin, dict) and type(lin.get("schema")) is int
                and lin["schema"] == 1 and lin.get("mode") == "inherited"
                and lin.get("artifacts") == artifacts):
            raise ValueError("missing or inconsistent inherited lineage")
        parent = lin.get("parent")
        if not isinstance(parent, dict) or set(parent) != {
                "run", "report_sha256", "artifacts"}:
            raise ValueError("missing parent provenance")
        name, expected, parent_artifacts = (
            parent["run"], parent["report_sha256"], parent["artifacts"])
        if not isinstance(parent_artifacts, dict):
            raise ValueError("missing parent artifacts")
    raise ValueError("ancestry depth limit")


def _anchor_matches(walk, previous):
    root = walk["chain"][-1]
    return (isinstance(previous, dict)
            and previous.get("candidate") == root["run"]
            and previous.get("report_sha256") == root["report_sha256"]
            and previous.get("adapter_sha256") == root["artifacts"]["adapter_model.safetensors"]
            and previous.get("status") == "evaluated")


def verify_chain(runs, candidate, expected_sha, revision, previous, limit=32, *, evaluation_scope="v44_m68k"):
    """Existing strict contract: a matching independent root is mandatory."""
    walk = _walk(runs, candidate, expected_sha, revision, limit,
                 evaluation_scope=evaluation_scope)
    if not _anchor_matches(walk, previous):
        raise ValueError("prior independent evaluation fingerprint mismatch")
    return dict(candidate=walk["candidate"], root=walk["root"],
                revision=walk["revision"], chain=walk["chain"],
                status="known_lineage_complete")


def diagnose_chain(runs, candidate, expected_sha, revision, previous, limit=32, *, evaluation_scope="v44_m68k"):
    """Diagnostic state only, even when the independent root matches.

    Explicit fresh provenance is required for an unanchored root, so a
    legacy absent lineage record never silently becomes a fresh root.
    Existing evaluation/holdout APIs reject this distinct status.
    """
    walk = _walk(runs, candidate, expected_sha, revision, limit,
                 evaluation_scope=evaluation_scope)
    anchored = _anchor_matches(walk, previous)
    if not anchored and not walk["explicit_fresh_record"]:
        raise ValueError("unanchored legacy root")
    return dict(**walk, status="structural_lineage_diagnostic",
                independent_root_matched=anchored,
                evaluation_admitted=False, model_evaluated=False,
                training=False, promoted=False)


def checked_reports(runs, lineage):
    """Check the hand-off from verify_chain before invoking any generator.

    The caller must supply a fresh, trusted verification result. This checks
    continuity against pinned reports, not the independent evaluation itself
    or the current bytes of adapters. Never accept an external receipt as
    authority to evaluate. Return reports in candidate-to-root order.
    """
    if (not isinstance(lineage, dict) or lineage.get("status") != "known_lineage_complete"
            or "independent_root_matched" in lineage or "explicit_fresh_record" in lineage):
        raise ValueError("unverified lineage")
    chain = lineage.get("chain")
    if (not isinstance(chain, list) or not 2 <= len(chain) <= 32
            or any(not isinstance(item, dict) for item in chain)):
        raise ValueError("invalid chain")
    for field, index in (("candidate", 0), ("root", -1), ("child", 0), ("parent", 1)):
        if field in ("candidate", "root") or field in lineage:
            if lineage.get(field) != chain[index].get("run"):
                raise ValueError("lineage endpoint mismatch")

    reports = []
    seen = set()
    for i, item in enumerate(chain):
        name = item.get("run")
        path = verified_dir(runs, name)
        if name in seen:
            raise ValueError("repeated run")
        seen.add(name)
        report = read_pinned_report(path / "report.json", item.get("report_sha256"))
        if i == 0:
            scope = report.get("evaluation_scope")
        precondition(report, lineage.get("revision"), scope)
        if (type(item.get("shard")) is not int
                or item["shard"] != report.get("continuous_shard")):
            raise ValueError(f"lineage shard mismatch at index {i}")
        lin = report.get("lineage")
        inherited = i + 1 < len(chain)
        if report.get("prior_experimental") is not inherited:
            raise ValueError(f"lineage depth mismatch at index {i}")
        if inherited or lin is not None:
            if (not isinstance(lin, dict) or lin.get("artifacts") != item.get("artifacts")
                    or lin.get("mode") != ("inherited" if inherited else "fresh")):
                raise ValueError(f"lineage record mismatch at index {i}")
            parent = None
            if inherited:
                following = chain[i+1]
                parent = {k: following.get(k) for k in ("run", "report_sha256", "artifacts")}
            if "parent" not in lin or lin["parent"] != parent:
                raise ValueError(f"lineage parent mismatch at index {i}")
        reports.append(report)
    return reports


def verified_exclusions(runs, lineage, regenerate, operand_key):
    """Regenerate *all* recorded train/validation/test splits using trusted
    verified_batch, not report-supplied prompts. Return local-only rows/keys
    for the subsequent holdout builder. No holdout is admitted here.
    """
    rows = []
    for report in checked_reports(runs, lineage):
        batch = regenerate(report)
        for split, expected in (("train", 80), ("validation", 10), ("test", 10)):
            data = batch[split]
            if len(data) != expected:
                raise ValueError("unexpected lineage split size")
            rows.extend(data)
    keys = {operand_key(row) for row in rows}
    if None in keys:
        raise ValueError("unrecognized lineage operand")
    return rows, keys


def summarize_exclusions(rows, keys):
    """Only aggregate counts; individual prompts/answers remain local."""
    return dict(lineage_rows=len(rows), lineage_unique_keys=len(keys),
                evaluation_admitted=False, model_evaluated=False,
                training=False, promoted=False)
