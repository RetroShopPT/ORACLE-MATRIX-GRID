"""Experimental, bounded paired attribution for a single added chat EOS.

Only trusted local generator callbacks; no model, files, promotion, retries,
or prompt/token persistence. Changes only diagnostic granularity, not scores.
"""
from collections import Counter
from completion_diagnostics import Counts, FAMILIES, inspect_completion
from keyed_pairs import ordered_keyed_generator
from paired_run import run_pairs, terminal

CATEGORIES = ("exact_prefix_transition", "prefix_diverged", "baseline_only",
              "candidate_only", "neither")


def run_terminal_control_pairs(rows, generate_keyed, check, *, legacy_eos,
                               chat_eos, pad_id, budget, special_ids, decode,
                               batch_size=4, paired=False, answer_attribution=False):
    """Baseline uses legacy EOS; candidate adds exactly the qualified chat ID.

    Every pair is correlated using tickets from submission. With paired=False
    report the pre-existing arm marginals (not a causal estimate); when true,
    report disjoint per-family categories. Exact prefix requires equal raw
    tokens through the first chat EOS; it does not prove a correct answer or
    determinism of the underlying model. The caller must separately qualify
    the tokenizer and keep model, sampling, prompts and runtime fixed.
    """
    # Opt-in only: split exact token-prefix observations by the same strict
    # expected-answer scorer. Never reclassify the incomplete baseline.
    if type(answer_attribution) is not bool or answer_attribution and paired is not True:
        raise ValueError("answer attribution requires paired diagnostics")
    if type(paired) is not bool or type(rows) not in (tuple, list):
        raise ValueError("invalid configuration")
    if not 1 <= len(rows) <= 256 or type(budget) is not int or not 1 <= budget <= 512:
        raise ValueError("control bounds")
    if type(batch_size) is not int or not 1 <= batch_size <= 16:
        raise ValueError("control bounds")
    if (type(legacy_eos) not in (tuple,list) or not 1 <= len(legacy_eos) <= 8192 or
        type(special_ids) not in (tuple,list,set,frozenset) or len(special_ids) > 8192):
        raise ValueError("invalid terminal metadata")
    legacy, special = tuple(legacy_eos), tuple(special_ids)
    def valid(i): return type(i) is int and 0 <= i < 2**31
    if (not all(valid(i) for i in (*legacy, *special, chat_eos, pad_id)) or
        len(set(legacy)) != len(legacy) or
        not set(legacy) <= set(special) or chat_eos not in special or
        chat_eos in legacy or chat_eos == pad_id):
        raise ValueError("invalid added terminal")
    controls = set(special) | {pad_id}
    eos = {"baseline": legacy, "candidate": legacy + (chat_eos,)}
    rows = tuple(rows)
    expected = Counter(r["family"] for r in rows)
    if not set(expected) <= set(FAMILIES):
        raise ValueError("unknown family")
    counts = Counts({f: expected[f] for f in FAMILIES})
    marginals = {arm: {"chat_payload": 0, "chat_terminal": 0} for arm in eos}
    partitions = {f: {c: 0 for c in CATEGORIES} for f in FAMILIES}
    attribution = {f: dict(exact_prefix_correct=0, exact_prefix_incorrect=0,
        other_gain=0, other_regression=0, other_both_correct=0,
        other_neither_correct=0) for f in FAMILIES}
    generate = ordered_keyed_generator(generate_keyed)
    pending = {}
    cursor = {arm: 0 for arm in eos}

    def observe(arm, prompts):
        start = cursor[arm]
        group = rows[start:start+batch_size]
        if prompts != tuple(r["prompt"] for r in group):
            raise ValueError("batch mismatch")
        sequences, timing = generate(arm, prompts)
        output, tokens = [], 0
        for offset, (row, seq) in enumerate(zip(group, sequences)):
            evidence, n, code = inspect_completion(seq, eos[arm], pad_id, budget, special, decode)
            payload, ended, _ = terminal(seq, eos[arm], pad_id, budget)
            seen = chat_eos in payload
            stopped = ended and seq[n-1] == chat_eos
            counts.add(arm, row["family"], code)
            marginals[arm]["chat_payload"] += int(seen)
            marginals[arm]["chat_terminal"] += int(stopped)
            if paired:
                # A baseline occurrence is the first chat marker in payload,
                # not an earlier legacy terminal. For candidate, require
                # chat as terminal and a control-free prefix (may be empty).
                prefix = (tuple(payload[:payload.index(chat_eos)]) if arm=="baseline" and seen
                          else tuple(payload) if arm=="candidate" and stopped else None)
                clean = prefix is not None and set(prefix).isdisjoint(controls)
                k = start + offset
                correct = (evidence["complete"] and evidence["text"].strip() == row["answer"]) if answer_attribution else None
                current = (arm, seen if arm=="baseline" else stopped, prefix, clean, correct)
                if k not in pending:
                    pending[k] = current
                else:
                    other = pending.pop(k)
                    if other[0] == arm:
                        raise ValueError("same arm twice")
                    b, c = (current, other) if arm=="baseline" else (other, current)
                    if b[1] and c[1]:
                        label = "exact_prefix_transition" if b[3] and c[3] and b[2] == c[2] else "prefix_diverged"
                    elif b[1]:
                        label = "baseline_only"
                    elif c[1]:
                        label = "candidate_only"
                    else:
                        label = "neither"
                    partitions[row["family"]][label] += 1
                    if answer_attribution:
                        if label == "exact_prefix_transition":
                            # An exact clean prefix with chat in baseline payload
                            # is incomplete in baseline, complete in candidate.
                            # Only a correct candidate is a strict-answer gain.
                            if b[4] or not c[3]:
                                raise ValueError("inconsistent exact transition")
                            outcome = "exact_prefix_correct" if c[4] else "exact_prefix_incorrect"
                        elif b[4] and c[4]:
                            outcome = "other_both_correct"
                        elif b[4]:
                            outcome = "other_regression"
                        elif c[4]:
                            outcome = "other_gain"
                        else:
                            outcome = "other_neither_correct"
                        attribution[row["family"]][outcome] += 1
            output.append(evidence)
            tokens += n
        cursor[arm] += len(group)
        return output, {"total_ms": timing["total_ms"], "first_step_ms": timing["first_step_ms"], "tokens": tokens}

    result = run_pairs(rows, observe, check, batch_size)
    if pending or any(n != len(rows) for n in cursor.values()):
        raise ValueError("partial paired control")
    result["completion_reasons"] = counts.finish(result["scores"])
    result["chat_marginals"] = marginals
    if paired:
        if any(sum(partitions[f].values()) != expected[f] for f in FAMILIES):
            raise ValueError("incomplete transition partition")
        result["chat_terminal_transitions"] = partitions
    if answer_attribution:
        for f, a in attribution.items():
            n = expected[f]
            exact = a["exact_prefix_correct"] + a["exact_prefix_incorrect"]
            if sum(a.values()) != n or exact != partitions[f]["exact_prefix_transition"]:
                raise ValueError("incomplete answer attribution")
            if n:
                score = result["scores"][f]
                if (score["gains"] != a["exact_prefix_correct"] + a["other_gain"]
                        or score["regressions"] != a["other_regression"]
                        or score["baseline"] != a["other_both_correct"] + a["other_regression"]
                        or score["candidate"] != a["other_both_correct"] + a["other_gain"] + a["exact_prefix_correct"]):
                    raise ValueError("answer attribution disagrees with strict scoring")
        result["answer_attribution"] = attribution
    return result
