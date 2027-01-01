"""SWAP diagnostic. The tool exposes both words. Only prompt strings go to generate."""
from collections import Counter
import math
from swap_hex import convert, hex_rows
from swap_paired_run import timing, VARIANTS

ARMS = ("low_a", "low_b", "high_a", "high_b")


def make_rows(xs):
    if not xs or len(xs) % 4:
        raise ValueError("expected full groups of four")
    reference = hex_rows(xs)
    rows = []
    for i, x in enumerate(xs):
        raw = x.to_bytes(4, "big")
        values = (raw[2:].hex().upper(), raw[:2].hex().upper())
        if values != tuple(r["answer"] for r in reference[3*i+1:3*i+3]):
            raise ValueError("reference mismatch")
        fields = (f"LOW={values[0]}", f"HIGH={values[1]}")
        for j, arm in enumerate(ARMS):
            target = j // 2
            first = (i+j) % 2
            name = ("LOW", "HIGH")[target]
            prompt = (f"{fields[first]}, {fields[1-first]}. "
                      f"Copy only the value of {name}. Give exactly four hex digits.")
            rows.append(dict(mode=arm, prompt=prompt, answer=values[target],
                             position=int(first != target), other=values[1-target]))
    return rows


def score(c, x, answers):
    flags = {}
    for key in ("low", "high"):
        left, right = (answers[key, p] for p in (0, 1))
        codes = (left[0], right[0])
        flags[key] = codes == ("exact", "exact")
        c[key + "_robust"] += int(flags[key])
        c[key + "_always_left"] += int(codes == ("exact", "other"))
        c[key + "_always_right"] += int(codes == ("other", "exact"))
    flags["both"] = flags["low"] and flags["high"]
    c["both_robust"] += int(flags["both"])
    # LOW on the left implies HIGH on the right in the same display.
    for p in (0, 1):
        (lo, l), (hi, h) = answers["low", p], answers["high", 1-p]
        if lo != "exact" or hi != "exact":
            c["first_low" if lo != "exact" else "first_high"] += 1
            continue
        if int(l+h, 16) != (x % 65536)*65536 + x//65536:
            raise ValueError("reconstruction mismatch")
        c["assisted_exact"] += 1
    return flags


def evaluate(xs, rows, generate, check):
    if rows != make_rows(xs):
        raise ValueError("changed prompts, order or labels")
    scores = {v: Counter() for v in VARIANTS}
    times = {v: {a: [] for a in ARMS} for v in VARIANTS}
    changes = {k: Counter() for k in ("low", "high", "both")}
    for start in range(0, len(xs), 4):
        reverse = (start//4) % 2
        paired = {}
        for variant in VARIANTS[::-1] if reverse else VARIANTS:
            c = scores[variant]
            results = [{} for _ in range(4)]
            for j in ((3, 2, 1, 0) if reverse else (0, 1, 2, 3)):
                check()
                batch = rows[4*start+j:4*(start+4):4]
                outputs, metric = generate(variant, tuple(r["prompt"] for r in batch))
                check()
                t, f, n = (metric[k] for k in ("total_ms", "first_step_ms", "tokens"))
                if (len(outputs) != 4 or type(n) is not int or not 4 <= n <= 64
                        or not all(type(a) in (float, int) and math.isfinite(a) for a in (t,f))
                        or not (t > 0 and 0 <= f <= t)):
                    raise ValueError("missing output or invalid timing")
                times[variant][ARMS[j]].append((t,f,n))
                for i, (row, evidence) in enumerate(zip(batch, outputs)):
                    code, _ = convert(row, evidence)
                    if code == "wrong" and evidence["text"] == row["other"]:
                        code = "other"
                    key = row["mode"].split("_")[0]
                    pos = row["position"]
                    c[key + ("_left_" if pos == 0 else "_right_") + code] += 1
                    results[i][key, pos] = (code, evidence["text"])
            paired[variant] = [score(c, xs[start+i], values) for i, values in enumerate(results)]
        for a,b in zip(paired["baseline"],paired["candidate"]):
            for key, counts in changes.items():
                counts["unchanged" if a[key] == b[key] else "gain" if b[key] else "regression"] += 1
    check()
    return dict(cases=len(xs), scores=scores, changes=changes, batch=4,
                generation={v:{a:timing(t) for a,t in by_arm.items()}
                            for v,by_arm in times.items()})
