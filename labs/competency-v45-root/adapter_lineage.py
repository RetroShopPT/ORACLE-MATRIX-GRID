"""Versioned, content-addressed adapter lineage; no model loading or data ingestion."""
import hashlib
import json
import re
from pathlib import Path

RUN = re.compile(r"(?:continuous-[0-9]+|[0-9]{4}-[0-9]{2}-[0-9]{2})\Z")
FILES = ("adapter_model.safetensors", "adapter_config.json")
SCOPE = ("domain", "revision", "curriculum_generation", "bank_sha256")


def sha256(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or linked artifact")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_record(adapter):
    adapter = Path(adapter)
    if adapter.is_symlink() or not adapter.is_dir():
        raise ValueError("missing or linked adapter")
    return {name: sha256(adapter / name) for name in FILES}


def parent_record(report):
    report = Path(report)
    if report.name != "report.json" or not RUN.fullmatch(report.parent.name):
        raise ValueError("invalid run name")
    if report.parent.is_symlink():
        raise ValueError("linked run")
    return {"run": report.parent.name, "report_sha256": sha256(report),
            "artifacts": artifact_record(report.parent / "adapter")}


def lineage_record(parent, adapter=None):
    return {"schema": 1, "mode": "fresh" if parent is None else "inherited",
            "parent": parent,
            "artifacts": artifact_record(adapter) if adapter is not None else None}


def verify_chain(runs, run, limit=1024):
    """Distinguish verified artifact ancestry from unknown legacy and invalid links.

    A verified chain is not proof of data independence or learning quality.
    Never reconstruct a missing parent from timestamps or ordering.
    """
    runs = Path(runs)
    seen = set()
    expected = None
    depth = 0
    try:
        while depth < limit:
            if not isinstance(run, str) or not RUN.fullmatch(run):
                raise ValueError("invalid run name")
            if run in seen:
                raise ValueError("cycle")
            seen.add(run)
            p = runs / run / "report.json"
            actual = parent_record(p)
            if expected is not None and actual != expected:
                raise ValueError("parent fingerprint mismatch")
            row = json.loads(p.read_bytes())
            scope = tuple(row.get(k) for k in SCOPE)
            if any(v is None for v in scope):
                raise ValueError("missing scope")
            if row.get("accepted_experimental") is not True:
                raise ValueError("not accepted experimental")
            if depth and scope != previous_scope:
                raise ValueError("scope mismatch")
            previous_scope = scope
            depth += 1
            if row.get("lineage") is None:
                return {"status": "legacy_unknown", "depth": depth,
                        "reason": "explicit lineage absent"}
            item = row["lineage"]
            if not isinstance(item, dict) or type(item.get("schema")) is not int or item["schema"] != 1:
                raise ValueError("unknown lineage schema")
            if item.get("artifacts") != actual["artifacts"]:
                raise ValueError("artifact fingerprint mismatch")
            mode, parent = item.get("mode"), item.get("parent")
            if mode == "fresh" and "parent" in item and parent is None and row.get("prior_experimental") is False:
                return {"status": "verified", "depth": depth, "reason": "explicit fresh root"}
            if mode != "inherited" or row.get("prior_experimental") is not True or not isinstance(parent, dict):
                raise ValueError("inconsistent ancestry")
            expected, run = parent, parent.get("run")
        raise ValueError("chain depth limit")
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        # Do not expose paths or artifact contents in audit summaries.
        return {"status": "invalid", "depth": depth,
                "reason": str(exc) if isinstance(exc, ValueError) and not isinstance(exc, json.JSONDecodeError)
                else type(exc).__name__}


def capture_parent(report):
    """Metadata collection must not alter model selection or training results."""
    if report is None:
        return None
    try:
        return parent_record(report)
    except (OSError, ValueError):
        return {"error": "parent_capture_failed"}


def capture_lineage(parent, adapter=None):
    try:
        return lineage_record(parent, adapter)
    except (OSError, ValueError):
        return {"schema": 1, "mode": "unknown", "error": "artifact_capture_failed"}
