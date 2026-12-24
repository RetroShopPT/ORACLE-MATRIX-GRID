"""Diagnostic-only qualification of known C v42 ancestry, even if its root is unknown.

No model calls, admission, training, or data writes. Never infer a missing
parent from timestamps. Exact overlap covers all recorded rows; native input
projection covers only the C unsigned XOR-shift low-byte question family.
"""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from lineage import artifact_hashes, sha, verified_dir
from multigeneration import read_pinned_report

SPLITS = {"train": 80, "validation": 10, "test": 10}
NATIVE = re.compile(r"C: uint32_t x=(\d+)u; x \^= x >> (\d+); return x & 255u;")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def native_key(prompt):
    """Project exactly the input bits read by the expression, not its answer."""
    m = NATIVE.fullmatch(prompt)
    if m is None:
        return None
    x, n = map(int, m.groups())
    if not (0 <= x < 2**32 and 1 <= n <= 12):
        return None
    return n, x & (255 | (255 << n))


def overlap(source, target):
    exact = {r["prompt"] for r in source}
    projected = {k for r in source if (k := native_key(r["prompt"])) is not None}
    target_native = [k for r in target if (k := native_key(r["prompt"])) is not None]
    return dict(source_rows=len(source), target_rows=len(target),
                exact_hits=sum(r["prompt"] in exact for r in target),
                native_source_recognized=sum(native_key(r["prompt"]) is not None for r in source),
                native_target_recognized=len(target_native),
                native_projected_hits=sum(k in projected for k in target_native))


def verified_batch(report, raw, rows, *, domain="c"):
    if hashlib.sha256(raw).hexdigest() != report["bank_sha256"]:
        raise ValueError("unverified bank")
    shard = report.get("continuous_shard")
    if type(shard) is not int or shard < 0:
        raise ValueError("invalid shard")
    batch = rows[100*shard:100*(shard+1)]
    if len(batch) != 100 or any(r.get("domain") != domain for r in batch):
        raise ValueError("unexpected batch domain or size")
    split = {s: [r for r in batch if r.get("split") == s] for s in SPLITS}
    if any(len(split[s]) != count for s, count in SPLITS.items()):
        raise ValueError("unexpected split size")
    if any(not isinstance(r.get("id"), str) or not isinstance(r.get("prompt"), str) for r in batch):
        raise ValueError("invalid row")
    if len({r["id"] for r in batch}) != 100:
        raise ValueError("duplicate row identity")
    ids = {s: digest(sorted(r["id"] for r in sub)) for s, sub in split.items()}
    if ids != report.get("batch_split_sha256") or digest(split) != report.get("batch_sha256"):
        raise ValueError("batch fingerprint mismatch")
    return split


def _audit(runs, bank, candidate, expected, revision, limit, *, domain, compare, projection_scope):
    """Shared bounded diagnostic; public entry points select a fixed domain."""
    if type(limit) is not int or not 1 <= limit <= 32:
        raise ValueError("invalid ancestry depth limit")
    bank = Path(bank)
    if bank.is_symlink() or not bank.is_file():
        raise ValueError("invalid bank")
    raw = bank.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines()]
    chain, batches, seen, shards = [], [], set(), set()
    parent_artifacts, scope = None, None
    name = candidate
    for _ in range(limit):
        if name in seen:
            raise ValueError("cyclic lineage")
        seen.add(name)
        path = verified_dir(runs, name)
        row = read_pinned_report(path / "report.json", expected)
        if not (row.get("evaluation_scope") == "v42_project_traces" and row.get("domain") == domain
                and row.get("revision") == revision and row.get("accepted_experimental") is True
                and row.get("adapter_saved") is True and row.get("promoted") is False
                and row.get("practice_replay_ids") == []):
            raise ValueError("unsupported experiment provenance")
        now_scope = tuple(row.get(k) for k in ("model", "curriculum_generation", "bank_sha256"))
        if any(v is None for v in now_scope) or (scope is not None and scope != now_scope):
            raise ValueError("model or curriculum mismatch")
        scope = now_scope
        shard = row.get("continuous_shard")
        if type(shard) is not int or shard in shards:
            raise ValueError("invalid or reused shard")
        shards.add(shard)
        artifacts = artifact_hashes(path)
        if parent_artifacts is not None and artifacts != parent_artifacts:
            raise ValueError("parent artifact mismatch")
        batches.append(verified_batch(row, raw, rows, domain=domain))
        chain.append((name, expected))
        lin = row.get("lineage")
        inherited = row.get("prior_experimental")
        if lin is None:
            # Missing ancestry cannot become a fresh root; even a legacy
            # fresh report is not an independent evaluation anchor.
            if type(inherited) is not bool:
                raise ValueError("invalid inheritance flag")
            boundary = "legacy_unknown" if inherited else "legacy_fresh_unanchored"
            break
        if not isinstance(lin, dict) or type(lin.get("schema")) is not int or lin["schema"] != 1 or lin.get("artifacts") != artifacts:
            raise ValueError("invalid lineage evidence")
        if lin.get("mode") == "fresh" and inherited is False and "parent" in lin and lin["parent"] is None:
            boundary = "explicit_fresh_unanchored"
            break
        parent = lin.get("parent")
        if (lin.get("mode") != "inherited" or inherited is not True or not isinstance(parent, dict)
                or set(parent) != {"run", "report_sha256", "artifacts"}
                or not isinstance(parent["artifacts"], dict)):
            raise ValueError("invalid parent evidence")
        name, expected, parent_artifacts = parent["run"], parent["report_sha256"], parent["artifacts"]
    else:
        raise ValueError("ancestry depth limit")
    all_ids = [r["id"] for batch in batches for sub in batch.values() for r in sub]
    if len(all_ids) != len(set(all_ids)):
        raise ValueError("reused row identity in lineage")
    # Only training rows are exposures. Prior validation/test are useful
    # exclusion evidence but are not counted as training.
    prior_train = [r for b in batches[1:] for r in b["train"]]
    all_train = batches[0]["train"] + prior_train
    metrics = {}
    for split in ("validation", "test"):
        target = batches[0][split]
        metrics["current_train_to_"+split] = compare(batches[0]["train"],target)
        metrics["known_prior_train_to_"+split] = compare(prior_train,target)
        metrics["known_all_train_to_"+split] = compare(all_train,target)
    if sha(bank) != scope[2] or any(sha(verified_dir(runs, n)/"report.json") != pin for n,pin in chain):
        raise ValueError("source changed during audit")
    return dict(status=boundary, known_reports=len(chain), verified_parent_links=len(chain)-1,
                known_rows=len(all_ids), known_train=len(all_train), known_validation=10*len(chain),
                known_test=10*len(chain), known_prior_train=len(prior_train),
                metrics=metrics, native_projection_scope=projection_scope,
                anchored_independent_evaluation=False, evaluation_admitted=False,
                model_evaluated=False, training=False, promoted=False)

def audit(runs, bank, candidate, expected, revision, limit=32):
    """Return only C aggregates. Unknown ancestry always remains unqualified."""
    return _audit(runs, bank, candidate, expected, revision, limit, domain="c",
                  compare=overlap, projection_scope="C uint32 XOR right shift low byte only")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("bank", type=Path)
    parser.add_argument("candidate")
    parser.add_argument("sha256")
    parser.add_argument("revision")
    args = parser.parse_args()
    print(json.dumps(audit(args.runs,args.bank,args.candidate,args.sha256,args.revision),sort_keys=True))
