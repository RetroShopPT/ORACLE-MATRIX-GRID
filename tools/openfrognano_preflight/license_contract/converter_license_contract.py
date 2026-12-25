"""Audit the fixed source-license evidence for the alternative converter lock.

No imports of candidate packages, no network, no authorization or gate changes.
Manual review classifications are bound to an immutable manifest; a new release
needs a new review. This is not an SPDX parser or legal approval.
"""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path

EVIDENCE_SHA256 = "ceda992642b0efc5a26f5275f3f1a0d29e0831e3c2ecf921362a11e2e11ca444"
NAMES = frozenset("colorama jinja2 mpmath numpy packaging regex sympy torch tqdm transformers".split())
FIELDS = ("name", "version", "filename", "sha256", "metadata_sha256")
DIGEST = re.compile(r"[0-9a-f]{64}")
GIT_SHA = re.compile(r"[0-9a-f]{40}")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def read_evidence(raw):
    require(sha(raw) == EVIDENCE_SHA256, "evidence_digest")
    return json.loads(raw)

def pin(row):
    return {k: row[k] for k in FIELDS}

def inspect(evidence, source_dir, observed_pins):
    require({r["pin"]["name"] for r in evidence["rows"]} == NAMES
            and len(evidence["rows"]) == len(NAMES), "review_scope")
    by_name = {}
    for p in observed_pins:
        require(p["name"] not in by_name, "duplicate_pin")
        by_name[p["name"]] = pin(p)
    require(NAMES <= by_name.keys(), "missing_pin")
    seen_sources = set()
    rows = []
    for row in evidence["rows"]:
        p = row["pin"]
        name = p["name"]
        require(by_name[name] == p, "pin_mismatch:" + name)
        require(DIGEST.fullmatch(p["sha256"]) and
                DIGEST.fullmatch(p["metadata_sha256"]) and
                p["metadata_sha256"] == row["metadata_sha256_observed"],
                "metadata_binding:" + name)
        require(row["baseline"] == "blocked_license_review", "baseline_scope")
        source_bytes = 0
        for f in row["source_files"]:
            key = f["name"]
            require(re.fullmatch(r"[a-z0-9-]+", key) and key not in seen_sources,
                    "source_name")
            seen_sources.add(key)
            require(GIT_SHA.fullmatch(f["commit"]) and GIT_SHA.fullmatch(f["blob"]),
                    "source_commit")
            b = (source_dir / (key + ".txt")).read_bytes()
            require(len(b) == f["bytes"] and sha(b) == f["sha256"], "source_digest:" + key)
            git_blob = hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()
            require(git_blob == f["blob"], "source_blob:" + key)
            source_bytes += len(b)
        require(row["source_files"], "missing_license:" + name)
        rows.append({"name": name, "version": p["version"],
                     "status": row["status"], "source_bytes": source_bytes,
                     "source_files": len(row["source_files"])})
    return {"rows": rows, "source_files_verified": len(seen_sources),
            "source_bytes_verified": sum(r["source_bytes"] for r in rows),
            "source_declarations_matched": sum(r["status"] == "source_declaration_matched" for r in rows),
            "native_bundle_review_required": sum(r["status"] == "native_bundle_review_required" for r in rows),
            "source_link_unconfirmed": sum(r["status"] == "source_link_unconfirmed" for r in rows),
            "baseline_source_evidence_count": 0,
            "artifact_clearance_count": 0, "wheel_download_authorized": False,
            "installed": False, "converter_executed": False}

def run(root, lock=None):
    begin = time.perf_counter()
    evidence = read_evidence((root / "license-evidence.json").read_bytes())
    if lock is not None:
        raw = lock.read_bytes()
        require(sha(raw) == evidence["alternative_report_sha256"], "alternative_report_digest")
        pins = json.loads(raw)["wheels"]
    else:
        pins = [r["pin"] for r in evidence["rows"]]
    result = inspect(evidence, root / "source-witness", pins)
    result["observed_lock_verified"] = lock is not None
    result["seconds"] = time.perf_counter() - begin
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).parent)
    parser.add_argument("--lock", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.root, args.lock), sort_keys=True))
