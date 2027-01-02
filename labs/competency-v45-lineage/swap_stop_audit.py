"""Optional SWAP instrumentation. Keep the existing decoder's decision intact."""


def observe(tokens, eos, pad, budget, specials, decode, *, tokenizer_eos, evidence, counts):
    """Count joint outcomes in a caller-owned Counter, one per variant and mode.

    Use decode_evidence from the pinned transfer lab. Discard counters for any
    interrupted run. Never log the return value, which is for the scorer only.
    """
    ids, stop, special = tuple(tokens), tuple(eos), set(specials)
    if type(tokenizer_eos) is not int or tokenizer_eos < 0:
        raise ValueError("invalid tokenizer EOS")
    if tokenizer_eos not in special and tokenizer_eos not in stop:
        raise ValueError("unaccounted tokenizer EOS")
    item, n = evidence(ids, stop, pad, budget, special, decode)
    if type(n) is not int or not 1 <= n <= len(ids):
        raise ValueError("invalid evidence length")
    ended = ids[n - 1] in stop
    if not ended and n != len(ids):
        raise ValueError("unexpected short count")
    payload = ids[:n - 1] if ended else ids
    if tokenizer_eos in payload:
        control = "tokenizer_eos_present"
    elif not set(payload).isdisjoint(special | {pad}):
        control = "other_control"
    else:
        control = "clean"
    if item["complete"] is not (ended and control == "clean"):
        raise ValueError("inconsistent evidence")
    boundary = "generation_eos" if ended else ("at_limit" if n == budget else "short")
    counts[boundary + "/" + control] += 1
    return item, n
