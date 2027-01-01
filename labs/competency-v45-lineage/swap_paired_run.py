"""Experimental, paired SWAP scoring. No storage, generation or training policy."""
from collections import Counter
import math
from swap_pairs import build, diagnose, MODES

VARIANTS = ("baseline", "candidate")


def triplet(x, variant, tagged):
    """Tags come from the trusted batch boundary, never from generated text."""
    if variant not in VARIANTS or len(tagged) != 3:
        raise ValueError("variant or triplet")
    answers, missing = [], []
    for row, (source, prompt, evidence) in zip(build([x]), tagged):
        if source != variant or prompt != row["prompt"]:
            raise ValueError("unpaired response")
        if (type(evidence) is not dict or type(evidence.get("complete")) is not bool
                or type(evidence.get("text")) is not str):
            raise ValueError("unverified termination")
        if not evidence["complete"]:
            missing.append(row["mode"])
        answers.append(evidence["text"] if evidence["complete"] else None)
    return dict(diagnose(x, *answers), incomplete=missing)


def timing(samples):
    def percentiles(values):
        return {f"p{p}": round(sorted(values)[math.ceil(len(values)*p/100)-1], 3)
                for p in (50, 95, 99)}
    total, first, tokens = zip(*samples)
    return dict(batches=len(total), total_ms=percentiles(total),
                first_step_ms=percentiles(first), tokens=sum(tokens),
                tokens_per_second=round(1000*sum(tokens)/sum(total), 3))


def run(xs, rows, generate, check, batch=4):
    """Feed only prompts. Require ordered outputs from each synchronous call.

    generate must use the verified generation token contract before returning
    any evidence. The two component calls run sequentially for each group.
    """
    if type(batch) is not int or batch < 1 or len(xs) % batch or rows != build(xs):
        raise ValueError("invalid input or incomplete batch")
    scores = {v: Counter() for v in VARIANTS}
    samples = {v: {m: [] for m in MODES + ("assisted",)} for v in VARIANTS}
    changes = {m: Counter() for m in ("direct", "assisted")}
    for start in range(0, len(xs), batch):
        group = xs[start:start+batch]
        order = VARIANTS if (start//batch)%2 == 0 else VARIANTS[::-1]
        paired = {}
        for v in order:
            tagged = [[] for _ in group]
            stats = samples[v]
            for j, mode in enumerate(MODES):
                prompts = tuple(rows[3*(start+i)+j]["prompt"] for i in range(batch))
                check()
                outputs, metric = generate(v, prompts)
                check()
                t, f, n = (metric[k] for k in ("total_ms", "first_step_ms", "tokens"))
                if (len(outputs) != batch or type(n) is not int or n < batch or
                        not all(type(a) in (float, int) and math.isfinite(a) for a in (t,f))
                        or not (t > 0 and 0 <= f <= t)):
                    raise ValueError("partial batch or invalid timing")
                stats[mode].append((t,f,n))
                for bucket, p, e in zip(tagged, prompts, outputs):
                    bucket.append((v,p,dict(e)))
            lo, hi = stats["low"][-1], stats["high"][-1]
            stats["assisted"].append((lo[0]+hi[0],lo[1],lo[2]+hi[2]))
            paired[v] = [triplet(x,v,out) for x,out in zip(group,tagged)]
            for r in paired[v]:
                s = scores[v]
                for key in ("direct_correct","assisted_correct","direct_invalid","assisted_invalid"):
                    s[key] += int(r[key])
                s["first_" + (r["first_component_error"] or "none")] += 1
                s.update("incomplete_"+m for m in r["incomplete"])
                s["assisted_only"] += int(r["assisted_correct"] and not r["direct_correct"])
                s["direct_only"] += int(r["direct_correct"] and not r["assisted_correct"])
        for left, right in zip(paired["baseline"],paired["candidate"]):
            for m, c in changes.items():
                diff = int(right[m+"_correct"])-int(left[m+"_correct"])
                c["gain" if diff>0 else "regression" if diff<0 else "unchanged"] += 1
    check()
    return dict(cases=len(xs), batch=batch, scores=scores, changes=changes,
                generation={v:{k:timing(t) for k,t in s.items()} for v,s in samples.items()})
