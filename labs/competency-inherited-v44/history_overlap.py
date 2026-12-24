"""Read-only diagnostic of cumulative M68K v44 split contamination.

One row is one presentation, not necessarily a unique exercise. No prompts,
answers or operand keys are returned. This is diagnostic only: a clean result
does not admit an evaluation, change a gate, or demonstrate model learning.
"""
from collections import Counter
from multigeneration import read_pinned_report
from lineage import verified_dir

SPLITS = {"train": 80, "validation": 10, "test": 10}


def indexed(rows, operand_key):
    out = []
    for row in rows:
        prompt = row.get("prompt")
        if not isinstance(prompt, str) or not prompt:
            raise ValueError("invalid prompt")
        key = operand_key(row)
        if key is None:
            raise ValueError("unrecognized projection")
        out.append((prompt, key))
    return out


def overlaps(source, target):
    text = {p for p, _ in source}
    projected = {k for _, k in source}
    return {
        "source_presentations": len(source),
        "target_presentations": len(target),
        "exact_hits": sum(p in text for p, _ in target),
        "projected_hits": sum(k in projected for _, k in target),
    }


def audit_history(runs, lineage, regenerate, operand_key):
    """Use a freshly verified child-first chain and fingerprinted generator.

    All ancestor train presentations count as model exposure. Validation and
    test exposures are kept separate; prior scores belong to their original
    adapter and are not retroactively called incorrect after later training.
    """
    if lineage.get("status") != "known_lineage_complete":
        raise ValueError("unverified lineage")
    chain = lineage.get("chain")
    if not isinstance(chain, list) or not 2 <= len(chain) <= 32:
        raise ValueError("invalid chain")
    if len({item["run"] for item in chain}) != len(chain):
        raise ValueError("repeated run")
    previous = {s: [] for s in SPLITS}
    results = []
    for item in reversed(chain):
        path = verified_dir(runs, item["run"])
        report = read_pinned_report(path / "report.json", item["report_sha256"])
        data = regenerate(report)
        if set(data) != set(SPLITS) or any(
            len(data[s]) != n for s, n in SPLITS.items()
        ):
            raise ValueError("unexpected lineage split size")
        batch = {s: indexed(data[s], operand_key) for s in SPLITS}
        current = batch["train"]
        prior = previous["train"]
        # Same target rows and overlap definition for baseline/candidate.
        metrics = {}
        for split in ("validation", "test"):
            target = batch[split]
            metrics[split] = {
                "baseline_current_train": overlaps(current, target),
                "ancestor_train": overlaps(prior, target),
                "cumulative_train": overlaps(prior + current, target),
                "prior_validation": overlaps(previous["validation"], target),
                "prior_test": overlaps(previous["test"], target),
                "prior_evaluation_to_current_train": overlaps(
                    previous[split], current
                ),
            }
        metrics["test"]["cumulative_validation"] = overlaps(
            previous["validation"] + batch["validation"], batch["test"]
        )
        results.append({"generation_index": len(results), "metrics": metrics})
        for split in SPLITS:
            previous[split].extend(batch[split])
    totals = {}
    for split in ("validation", "test"):
        for metric in results[0]["metrics"][split]:
            counts = Counter()
            for row in results:
                entry = row["metrics"][split][metric]
                counts.update({k: entry[k] for k in (
                    "target_presentations", "exact_hits", "projected_hits"
                )})
            totals[f"{split}_{metric}"] = dict(counts)
    return {
        "generations": len(results),
        "train_presentations": len(previous["train"]),
        "unique_train_exact": len({p for p, _ in previous["train"]}),
        "unique_train_projected": len({k for _, k in previous["train"]}),
        "per_generation": results,
        "totals": totals,
        "current": results[-1]["metrics"],
        "evaluation_admitted": False,
        "training": False,
        "promoted": False,
    }
