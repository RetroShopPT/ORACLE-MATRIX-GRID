"""Diagnostic only. Score low-word choices in both orders, plus isolated copies."""
from collections import Counter
import math
from swap_hex import convert, hex_rows
from swap_paired_run import timing, VARIANTS

ARMS = ("menu_a", "menu_b", "copy")


def make_rows(xs):
    if not xs or len(xs) % 4:
        raise ValueError("expected full groups of four")
    lows = hex_rows(xs)[1::3]
    used = {w for x in xs for w in (x & 65535, x >> 16)}
    # Odd stride visits all uint16 values once. Do not copy evaluation halves.
    controls = ((0x037D + 40503*i) % 65536 for i in range(65536))
    fresh = iter(w for w in controls if w not in used)
    if 65536 - len(used) < len(xs):
        raise ValueError("insufficient controls")
    result = []
    for i, (x, row) in enumerate(zip(xs, lows)):
        raw = x.to_bytes(4, "big")
        high, low = raw[:2].hex().upper(), raw[2:].hex().upper()
        if low != row["answer"] or low == high:
            raise ValueError("reference mismatch")
        for j in (0, 1):
            order = (i+j) % 2
            left, right = (high, low) if order else (low, high)
            prompt = row["prompt"] + f" Choose one of [{left}, {right}]."
            result.append(dict(mode="low", prompt=prompt, answer=low,
                               position=order, other=high))
        w = f"{next(fresh):04X}"
        result.append(dict(mode="copy", prompt=f"Copy exactly these four hex digits: {w}",
                           answer=w))
    return result


def outcome(row, evidence):
    code, _ = convert(row, evidence)
    if code == "wrong" and evidence["text"] == row.get("other"):
        return "distractor"
    return code


def evaluate(xs, rows, generate, check):
    if rows != make_rows(xs):
        raise ValueError("changed prompts, order or labels")
    scores = {v: Counter() for v in VARIANTS}
    times = {v: {a: [] for a in ARMS} for v in VARIANTS}
    changes = Counter()
    for start in range(0, len(xs), 4):
        groups = [rows[3*start+j:3*(start+4):3] for j in range(3)]
        reverse = (start//4) % 2
        paired = {}
        for variant in VARIANTS[::-1] if reverse else VARIANTS:
            c = scores[variant]
            results = [[] for _ in range(4)]
            for j in ((1, 0, 2) if reverse else (0, 1, 2)):
                check()
                batch = groups[j]
                outputs, metric = generate(variant, tuple(r["prompt"] for r in batch))
                check()
                t, f, n = (metric[k] for k in ("total_ms", "first_step_ms", "tokens"))
                if (len(outputs) != 4 or type(n) is not int or not 4 <= n <= 64
                        or not all(type(a) in (float, int) and math.isfinite(a) for a in (t,f))
                        or not (t > 0 and 0 <= f <= t)):
                    raise ValueError("missing output or invalid timing")
                times[variant][ARMS[j]].append((t,f,n))
                for i, (row, evidence) in enumerate(zip(batch, outputs)):
                    code = outcome(row, evidence)
                    if j == 2:
                        c["copy_" + code] += 1
                    else:
                        results[i].append((row["position"], code))
                        c[("left_" if row["position"] == 0 else "right_") + code] += 1
            paired[variant] = []
            for pair in results:
                left, right = (s for _,s in sorted(pair))
                ok = left == right == "exact"
                paired[variant].append(ok)
                c["robust"] += int(ok)
                c["always_other"] += int(left == right == "distractor")
                c["always_left"] += int((left,right) == ("exact","distractor"))
                c["always_right"] += int((left,right) == ("distractor","exact"))
                c["outside_menu"] += int(any(code not in ("exact","distractor")
                                              for _,code in pair))
        for a,b in zip(paired["baseline"],paired["candidate"]):
            changes["unchanged" if a == b else "gain" if b else "regression"] += 1
    check()
    return dict(cases=len(xs), scores=scores, changes=changes, batch=4,
                generation={v:{a:timing(t) for a,t in by_arm.items()}
                            for v,by_arm in times.items()})
