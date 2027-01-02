"""Model-independent paired generation and strict terminal evidence checks."""
from collections import defaultdict
import math
from frozen_transfer import paired_scores


def terminal(tokens, eos_ids, pad_id, budget):
    """First EOS terminates; only padding may follow. Budget alone is not EOS."""
    if type(budget) is not int or budget <= 0 or len(tokens) > budget or not tokens:
        raise ValueError("invalid generation length")
    eos = set(eos_ids)
    if not eos or any(type(t) is not int or t < 0 for t in tokens):
        raise ValueError("invalid token evidence")
    for pos, t in enumerate(tokens):
        if t in eos:
            if any(x != pad_id for x in tokens[pos+1:]):
                raise ValueError("non-padding after terminal token")
            return tokens[:pos], True, pos + 1
    return tokens, False, len(tokens)


def percentile(values, p):
    return sorted(values)[math.ceil(p*len(values))-1]


def run_pairs(rows, generate, check, batch_size=4):
    """Alternating execution order, identical input batches, all-or-nothing score.

    generate receives only prompts, never expected answers or family labels.
    It returns id-free output evidence in the input order plus batch metrics.
    Do not persist raw generated answers when using real models.
    """
    if type(batch_size) is not int or batch_size <= 0 or not rows:
        raise ValueError("invalid batch")
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate identity")
    results = defaultdict(list)
    metrics = defaultdict(list)
    for i, start in enumerate(range(0, len(rows), batch_size)):
        group = rows[start:start+batch_size]
        prompts = tuple(r["prompt"] for r in group)
        for variant in (("baseline", "candidate") if i%2==0 else ("candidate", "baseline")):
            check()
            out, times = generate(variant, prompts)
            check()
            if len(out) != len(group):
                raise ValueError("partial generation batch")
            for r, o in zip(group, out):
                if type(o.get("complete")) is not bool or not isinstance(o.get("text"),str):
                    raise ValueError("invalid completion evidence")
                results[variant].append(dict(id=r["id"], text=o["text"], complete=o["complete"]))
            total, first, tokens = times["total_ms"],times["first_step_ms"],times["tokens"]
            if (not all(type(v) in (float,int) and math.isfinite(v) for v in (total,first))
                or not 0 <= first <= total or total <= 0 or type(tokens) is not int or tokens < 1):
                raise ValueError("invalid timing evidence")
            metrics[variant].append((total,first,tokens))
    scores=paired_scores(rows,results["baseline"],results["candidate"])
    summary={}
    for variant, values in metrics.items():
        total, first, tokens = zip(*values)
        summary[variant] = dict(batches=len(values),
          total_batch_ms={k:round(percentile(total,p),3) for k,p in (("p50",.5),("p95",.95),("p99",.99))},
          first_decode_step_batch_ms={k:round(percentile(first,p),3) for k,p in (("p50",.5),("p95",.95),("p99",.99))},
          output_tokens=sum(tokens),aggregate_tokens_per_second=round(1000*sum(tokens)/sum(total),3))
    return dict(scores=scores,timing=summary,rows=len(rows),batch_size=batch_size,
                timing_scope="local batched generation; first decode step, not client TTFT")
