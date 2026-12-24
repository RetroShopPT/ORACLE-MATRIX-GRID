"""Qualify MC68000 IRQ boundary observations; results are not model scores."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROW = re.compile(r"eligible=([01]) unique=(\d+) synchronized=(\d+) moira=(\d+) baseline=(\d+) candidate=(\d+) hook=(\d+) post=(\d+)")
TRACE = {"T=0 unique=512 moira_first_boundary=512 moira=512 musashi=512 agreement=512",
         "T=1 unique=512 moira_first_boundary=512 moira=512 musashi=512 agreement=512"}
MOVE = "unique=8192 moira=8192 musashi=8192"

def qualify(irq, trace, move):
    rows = {}
    for line in irq.splitlines():
        if not line.startswith("eligible="):
            continue
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("malformed IRQ group")
        e, *counts = map(int, match.groups())
        if e in rows:
            raise ValueError("duplicate IRQ group")
        rows[e] = counts
    expected = {0: [2240]*7, 1: [1344, 1344, 1344, 0, 1344, 1344, 1344]}
    if rows != expected:
        raise ValueError("boundary, negative control, synchronization or post-state failed")
    trace_lines = trace.strip().splitlines()
    if len(trace_lines) != 2 or set(trace_lines) != TRACE or move.strip() != MOVE:
        raise ValueError("prior witness regression")
    return {"scope": "MC68000 supervisor T=0, IPL 0..6 autovectors; reference only",
            "unique_irq_cases": 3584, "masked_or_none": 2240, "eligible": 1344,
            "baseline_correct": 2240, "candidate_correct": 3584,
            "moira_correct": 3584, "eligible_baseline": 0, "eligible_candidate": 1344,
            "repeated_trace": 1024, "repeated_move": 8192,
            "runtime_changed": False, "model_weight_gain_verified": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    p = parser.parse_args().directory
    names = ("irq-result.txt", "nop_trace_witness-result.txt", "move_byte_witness-result.txt")
    data = [(p / n).read_bytes() for n in names]
    result = qualify(*(x.decode("utf-8-sig") for x in data))
    result["input_sha256"] = dict(zip(names,(hashlib.sha256(x).hexdigest() for x in data)))
    print(json.dumps(result,sort_keys=True))

if __name__ == "__main__":
    main()
