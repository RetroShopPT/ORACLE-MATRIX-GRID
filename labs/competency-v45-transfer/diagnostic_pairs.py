"""Experimental token-batch adapter for strict paired scoring.

The raw-token generator receives prompts only (and the requested arm).
No new scorer, model calls, filesystem writes, retry or production policy.
The returned diagnostic is per arm/family, not per prompt or token ID.
"""
from collections import Counter
from completion_diagnostics import Counts, FAMILIES, inspect_completion
from paired_run import run_pairs
from token_contract import decode_evidence


def run_token_pairs(rows, generate_tokens, check, *, eos_ids, pad_id, budget,
                    special_ids, decode, batch_size=4, diagnostics=False):
    """Call the unchanged runner with the same strict evidence in both modes.

    generate_tokens(arm, prompts) returns ordered token sequences and the
    raw generation timing fields total_ms and first_step_ms. Token counts
    are derived from the contract, never accepted from the generator.
    The existing positional result contract is preserved; this cannot
    detect a generator that silently swaps two otherwise valid payloads.
    """
    if type(diagnostics) is not bool or type(batch_size) is not int or batch_size <= 0 or not rows:
        raise ValueError("invalid adapter configuration")
    rows = tuple(rows)
    expected = Counter(r["family"] for r in rows)
    if not set(expected) <= set(FAMILIES):
        raise ValueError("unknown family")
    counts = Counts({f: expected[f] for f in FAMILIES}) if diagnostics else None
    eos, specials = tuple(eos_ids), tuple(special_ids)
    cursor = {"baseline": 0, "candidate": 0}

    def generate(arm, prompts):
        start = cursor[arm]
        group = rows[start:start+batch_size]
        if not group or prompts != tuple(r["prompt"] for r in group):
            raise ValueError("unexpected batch")
        seqs, timing = generate_tokens(arm, prompts)
        if len(seqs) != len(group):
            raise ValueError("partial generation batch")
        evidence = []
        total_tokens = 0
        for row, seq in zip(group, seqs):
            if counts is None:
                ev, n = decode_evidence(seq, eos, pad_id, budget, specials, decode)
            else:
                ev, n, code = inspect_completion(seq, eos, pad_id, budget, specials, decode)
                counts.add(arm, row["family"], code)
            evidence.append(ev)
            total_tokens += n
        cursor[arm] += len(group)
        return evidence, {"total_ms": timing["total_ms"],
                          "first_step_ms": timing["first_step_ms"], "tokens": total_tokens}

    result = run_pairs(rows, generate, check, batch_size)
    if any(v != len(rows) for v in cursor.values()):
        raise ValueError("partial adapter result")
    if counts is not None:
        result["completion_reasons"] = counts.finish(result["scores"])
    return result
