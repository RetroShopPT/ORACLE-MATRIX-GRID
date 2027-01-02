"""Fixed-width SWAP evaluation only. No repair, training or model access."""
import re
from collections import Counter
from time import perf_counter_ns
from swap_pairs import build
from swap_paired_run import run

HEX_SYSTEM = "Solve the trace. Output only uppercase hexadecimal digits without a prefix."


def hex_rows(xs):
    rows = build(xs)
    for i, row in enumerate(rows):
        width = 8 if row["mode"] == "direct" else 4
        x = xs[i // 3]
        prefix, query = row["prompt"].split(f"w0={x}, ")
        row["prompt"] = (f"{prefix}w0=0x{x:08X}, {query} "
                         f"Give exactly {width} hex digits including leading zeros.")
        row["answer"] = f'{int(row["answer"]):0{width}X}'
    return rows


def convert(row, evidence):
    """Preserve verified termination. An invalid complete value stays invalid."""
    if (type(evidence) is not dict or type(evidence.get("text")) is not str
            or type(evidence.get("complete")) is not bool):
        raise ValueError("unverified evidence")
    raw = evidence["text"]
    width = 8 if row["mode"] == "direct" else 4
    if not evidence["complete"]:
        return "missing", dict(evidence, text="")
    if not re.fullmatch(r"[0-9A-F]{%d}" % width, raw):
        return "format", dict(evidence, text="")
    label = "exact" if raw == row["answer"] else "wrong"
    return label, dict(evidence, text=str(int(raw, 16)))


def run_hex(xs, rows, hrows, generate, check, batch=4):
    if rows != build(xs) or hrows != hex_rows(xs):
        raise ValueError("changed paired rows")
    by_prompt = {r["prompt"]: h for r, h in zip(rows, hrows)}
    counts = {}
    conversion_ns = Counter()

    def trial(variant, prompts):
        targets = [by_prompt[p] for p in prompts]
        outputs, metric = generate(variant, tuple(t["prompt"] for t in targets))
        if len(outputs) != len(targets):
            raise ValueError("partial generation")
        converted = []
        for target, output in zip(targets, outputs):
            before = perf_counter_ns()
            code, evidence = convert(target, output)
            conversion_ns[variant] += perf_counter_ns() - before
            counts.setdefault(variant, Counter())[target["mode"]+"_"+code] += 1
            converted.append(evidence)
        return converted, metric

    result = run(xs, rows, trial, check, batch)
    result.update(diagnostics=counts, conversion_ns=conversion_ns)
    return result
