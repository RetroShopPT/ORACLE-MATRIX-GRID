"""Synthetic contracts. No checkpoint data, models or input files."""
import json
from lsr_extension import extension
from lsr_pairs import digest
from test_lsr_receipts import Receipts, pin, raw


def example(change=None):
    f = Receipts()
    f.setUp()
    rows = [{"prompt": f"MC68000: LSR.W #1,D0 with D0={x}. New carry bit?",
             "answer": str(x % 2)} for x in f.x]
    method = dict(batch=4, blocks=30, mode="compare_models-nf4-LSR.W-1",
                  rows=digest(rows), file="a"*64, exclusions="b"*64,
                  sources={"example": "c"*64})
    if change == "rows":
        method["rows"] = digest(rows[::-1])
    if change == "blocks":
        method["blocks"] = 29
    if change == "mode":
        method["mode"] = "other"
    f.spec["method"] = digest(method)
    f.rows.clear()
    f.blocks.clear()
    plan = dict(spec=f.spec.copy(), method=method)
    if change == "weights":
        plan["spec"]["weights"] = "f"*64
    if change == "digest":
        method["file"] = "d"*64
    data = raw(plan)
    if change == "duplicate":
        data = data.replace(b'"batch":', b'"batch": 8, "batch":')
    batch = 8 if change == "batch" else 4
    for i in range(2):
        f.step(i)
        f.blocks[-1]["meta"].update(plan_sha256=pin(data), batch_size=batch)
    blocks = tuple(map(raw, f.blocks))
    args = f.x, f.spec, blocks
    kw = dict(batch=batch, plan_hash=pin(data), prior_pins=[pin(blocks[0])],
              prior_tip=f.rows[0]["sha256"], new_pin=pin(blocks[1]), new_tip=f.rows[1]["sha256"])
    return args, kw, data


def baseline(*args, plan_bytes, **kw):
    if pin(plan_bytes) != kw["plan_hash"]:
        raise ValueError("wrong file")
    return extension(*args, **kw)


def run(fn):
    results = {}
    for case in (None, "batch", "weights", "digest", "rows", "mode", "blocks", "duplicate"):
        args, kw, data = example(case)
        try:
            state = fn(*args, plan_bytes=data, **kw)
        except ValueError:
            results[case or "valid"] = False
        else:
            assert state["completed"] == 40 and state["score"] is None
            results[case or "valid"] = True
    return results


if __name__ == "__main__":
    print("baseline", json.dumps(run(baseline)))
    from lsr_plan import checked_extension
    print("checked", json.dumps(run(checked_extension)))
