"""Isolated copy control. The caller owns generation, admission and timing."""
from collections import Counter
import math


def controls(values, excluded):
    if not values or any(type(v) is not int or not 0 <= v < 2**32 for v in values):
        raise ValueError("unsigned operands required")
    if len(set(values)) != len(values) or set(values).intersection(excluded):
        raise ValueError("overlap")
    return [dict(prompt=f"Copy this unsigned decimal integer exactly: {v}", answer=str(v))
            for v in values]


def compare(rows, generate, check, batch=4):
    """generate takes (variant, mode, prompts). Pass only its verified evidence."""
    if type(batch) is not int or batch < 1 or not rows or len(rows) % (2 * batch):
        raise ValueError("balanced order requires paired full batches")
    if controls([int(r["answer"]) for r in rows], ()) != rows:
        raise ValueError("control identity")
    variants = ("baseline", "candidate")
    modes = ("original", "dual")
    result = {}
    for variant in variants:
        result[variant] = {m: dict(times=[], first=[], counts=Counter()) for m in modes}
        result[variant]["changes"] = Counter()
    for i in range(0, len(rows), batch):
        group = rows[i:i+batch]
        rev = (i // batch) % 2
        for variant in variants[::-1] if rev else variants:
            ok = {}
            for mode in modes[::-1] if rev else modes:
                check()
                out, metrics = generate(variant, mode, tuple(r["prompt"] for r in group))
                check()
                total, first = (metrics[k] for k in ("total_ms", "first_step_ms"))
                if not all(type(v) in (float, int) and math.isfinite(v) for v in (total, first)):
                    raise ValueError("invalid times")
                if not 0 <= first <= total or total <= 0 or len(out) != batch:
                    raise ValueError("metrics or batch")
                dst = result[variant][mode]
                dst["times"].append(total)
                dst["first"].append(first)
                c = dst["counts"]
                ok[mode] = []
                for item, row in zip(out, group, strict=True):
                    if type(item["complete"]) is not bool or type(item["text"]) is not str:
                        raise ValueError("invalid evidence")
                    valid = item["complete"]
                    exact = valid and item["text"] == row["answer"]
                    ok[mode].append(exact)
                    c["exact" if exact else "wrong" if valid else "incomplete"] += 1
            for old, new in zip(ok["original"], ok["dual"], strict=True):
                result[variant]["changes"]["same" if old == new else "gain" if new else "loss"] += 1
    for v in variants:
        for m in modes:
            dst = result[v][m]
            for key in ("times", "first"):
                s = sorted(dst.pop(key))
                dst[key+"_ms"] = {str(p): round(s[math.ceil(len(s)*p/100)-1], 3)
                                  for p in (50, 95, 99)}
    return result


def stop_ids(mode, original, tokenizer_eos, special):
    """Return a fresh per-call list. Never modify generation_config."""
    ids = list(original)
    if not ids or any(type(i) is not int or i < 0 for i in ids + [tokenizer_eos]):
        raise ValueError("invalid stop ID")
    if tokenizer_eos not in special or tokenizer_eos in ids:
        raise ValueError("requires a distinct, registered tokenizer EOS")
    if mode == "dual":
        return ids + [tokenizer_eos]
    if mode == "original":
        return ids
    raise ValueError("invalid mode")
