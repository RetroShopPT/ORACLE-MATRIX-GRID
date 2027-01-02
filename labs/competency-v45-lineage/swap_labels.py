"""Change only field labels in the original LOW menu. No training or persistence."""
from collections import Counter
import math
from swap_choice import make_rows as original_rows, outcome
from swap_paired_run import timing, VARIANTS


def labelled_rows(xs):
    result = []
    for row in original_rows(xs):
        if row["mode"] == "copy":
            continue
        low, high = row["answer"], row["other"]
        fields = [low, high]
        named = ["LOW="+low, "HIGH="+high]
        if row["position"]:
            fields.reverse()
            named.reverse()
        suffix = "[" + ", ".join(fields) + "]."
        if not row["prompt"].endswith(suffix):
            raise ValueError("unexpected original choices")
        prompt = row["prompt"][:-len(suffix)] + "[" + ", ".join(named) + "]."
        result.append(dict(row, prompt=prompt))
    return result


def bounds(n, old, new):
    """Sharp bounds when only the original aggregate count is available."""
    if (any(type(x) is not int for x in (n, old, new))
            or n <= 0 or not 0 <= old <= n or not 0 <= new <= n):
        raise ValueError("invalid totals")
    return dict(gains=[max(0, new-old), min(n-old, new)],
                losses=[max(0, old-new), min(n-new, old)])


def run_labels(xs, rows, generate, check, prior):
    if rows != labelled_rows(xs):
        raise ValueError("mutation of questions or answers")
    scores = {v: Counter() for v in VARIANTS}
    times = {v: {"menu_a": [], "menu_b": []} for v in VARIANTS}
    changes = Counter()
    for start in range(0, len(xs), 4):
        reverse = (start//4) % 2
        paired = {}
        for variant in VARIANTS[::-1] if reverse else VARIANTS:
            c = scores[variant]
            results = [{} for _ in range(4)]
            for j in ((1, 0) if reverse else (0, 1)):
                check()
                batch = rows[2*start+j:2*(start+4):2]
                outputs, metric = generate(variant, tuple(r["prompt"] for r in batch))
                check()
                t, f, n = (metric[k] for k in ("total_ms", "first_step_ms", "tokens"))
                if (len(outputs) != 4 or type(n) is not int or not 4 <= n <= 64
                        or not all(type(a) in (float, int) and math.isfinite(a) for a in (t,f))
                        or not (t > 0 and 0 <= f <= t)):
                    raise ValueError("missing output or invalid timing")
                times[variant][("menu_a","menu_b")[j]].append((t,f,n))
                for i, (row, evidence) in enumerate(zip(batch, outputs)):
                    code = outcome(row, evidence)
                    pos = row["position"]
                    c[("left_" if pos == 0 else "right_") + code] += 1
                    results[i][pos] = code
            paired[variant] = []
            for pair in results:
                left, right = pair[0], pair[1]
                ok = left == right == "exact"
                c["robust"] += int(ok)
                c["always_other"] += int(left == right == "distractor")
                c["always_left"] += int((left,right) == ("exact","distractor"))
                c["always_right"] += int((left,right) == ("distractor","exact"))
                c["outside_menu"] += int(any(code not in ("exact","distractor")
                                              for code in pair.values()))
                paired[variant].append(ok)
        for a,b in zip(paired["baseline"],paired["candidate"]):
            changes["unchanged" if a == b else "gain" if b else "regression"] += 1
    check()
    return dict(cases=len(xs), scores=scores, changes=changes, batch=4,
                vs_original={v:bounds(len(xs),prior[v]["robust"],scores[v]["robust"])
                             for v in VARIANTS},
                generation={v:{a:timing(t) for a,t in by_arm.items()}
                            for v,by_arm in times.items()})


def response_form(row, evidence):
    """Report a closed category, never an output string or a repaired answer."""
    code = outcome(row, evidence)
    if code != "format":
        return code
    text = evidence["text"]
    if text in ("LOW", "HIGH"):
        return "name_" + text
    if text == "LOW=" + row["answer"]:
        return "assignment_LOW"
    if text == "HIGH=" + row["other"]:
        return "assignment_HIGH"
    return "empty" if text == "" else "other_format"


def inspect_formats(xs, generate, check):
    """Matched follow-up on new operands with no previous aggregate scores."""
    if len(xs) % 8:
        raise ValueError("two complete batches required")
    menus = {"original": [r for r in original_rows(xs) if r["mode"] != "copy"],
             "labels": labelled_rows(xs)}
    counts = {v: {m: Counter() for m in menus} for v in VARIANTS}
    times = {v: {m: [] for m in menus} for v in VARIANTS}
    for start in range(0,len(xs),4):
        reverse = (start//4) % 2
        for variant in VARIANTS[::-1] if reverse else VARIANTS:
            for j in (0,1):
                for key in reversed(menus) if j != reverse else menus:
                    check()
                    batch = menus[key][2*start+j:2*(start+4):2]
                    outputs, metric = generate(variant,tuple(r["prompt"] for r in batch))
                    check()
                    t,f,n = (metric[k] for k in ("total_ms","first_step_ms","tokens"))
                    if (len(outputs) != 4 or type(n) is not int or not 4 <= n <= 64
                            or not all(type(a) in (float,int) and math.isfinite(a) for a in (t,f))
                            or not (t > 0 and 0 <= f <= t)):
                        raise ValueError("missing output or invalid timing")
                    times[variant][key].append((t,f,n))
                    for row, evidence in zip(batch,outputs):
                        counts[variant][key][response_form(row,evidence)] += 1
    check()
    return dict(cases=len(xs),batch=4,scores=counts,
                generation={v:{k:timing(t) for k,t in by_menu.items()}
                            for v,by_menu in times.items()})
