"""Qualify the two MC68000 NOP trace witness runs; not a model score."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROW = re.compile(r"T=([01]) unique=(\d+) moira_first_boundary=(\d+) moira=(\d+) musashi=(\d+) agreement=(\d+)")
MOVE = "unique=8192 moira=8192 musashi=8192"

def parse(text):
    rows = {}
    for line in text.splitlines():
        if not line.startswith("T="):
            continue
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("malformed count row")
        t, *counts = map(int, match.groups())
        if t in rows:
            raise ValueError("duplicate trace group")
        rows[t] = counts
    if set(rows) != {0, 1}:
        raise ValueError("missing trace group")
    return rows

def qualify(off, on, move_off, move_on):
    baseline, candidate = parse(off), parse(on)
    common = [512] * 5
    negative = [512, 512, 512, 0, 0]
    if baseline != {0: common, 1: negative}:
        raise ValueError("negative control or no-trace group failed")
    if candidate != {0: common, 1: common}:
        raise ValueError("trace-enabled reference failed")
    if any(x.strip() != MOVE for x in (move_off, move_on)):
        raise ValueError("MOVE.B regression failed")
    return {"scope": "reference-only: MC68000 supervisor NOP, no IRQ",
            "unique_trace_cases": 1024, "baseline_musashi": 512,
            "candidate_musashi": 1024, "moira_each_mode": 1024,
            "traced_baseline": 0, "traced_candidate": 512,
            "repeated_move_cases": 8192, "move_pass_each_reference_each_mode": 8192,
            "runtime_changed": False, "model_weight_gain_verified": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    names = ("off-result.txt", "on-result.txt", "off-move-result.txt", "on-move-result.txt")
    contents = [(args.directory / name).read_bytes() for name in names]
    result = qualify(*(x.decode("utf-8-sig") for x in contents))
    result["input_sha256"] = dict(zip(names, (hashlib.sha256(x).hexdigest() for x in contents)))
    print(json.dumps(result, sort_keys=True))

if __name__ == "__main__":
    main()
