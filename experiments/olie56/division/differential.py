"""Compare single-step results with existing local OLIE 5.5 executables."""
from pathlib import Path
import os
import random
import subprocess
import sys
import olie_div as div

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "olie53"))
import worker
worker.guard()
cases = []
rng = random.Random(561)
for opcode in (0x80c1, 0x81c1):
    for dst in (0, 1, 32767, 32768, 65535, 65536, 0x7fffffff, 0x80000000, 0xffffffff):
        for src in (1, 2, 3, 0x7fff, 0x8000, 0xfffe, 0xffff):
            for cc in (0, 1, 16, 31):
                cases.append((opcode, dst, src, cc))
    for _ in range(1024):
        cases.append((opcode, rng.getrandbits(32), rng.randrange(1,65536), rng.randrange(32)))
data = "".join("%x %x %x %x\n" % row for row in cases).encode()
for label in ("mo", "original", "candidate"):
    exe = root / "olie55" / (label + ".exe")
    rows = subprocess.check_output([exe], input=data, timeout=30).splitlines()
    if len(rows) != len(cases):
        raise ValueError("short output")
    errors = []
    for case, row in zip(cases, rows):
        opcode, dst, src, cc = case
        d, q, _, flags = div.result("divu" if opcode == 0x80c1 else "divs", dst, src)
        mask = 19 if q is None else 31
        *regs, sr = (int(x, 16) for x in row.split())
        if regs != [d, src, 1024, 1280, 4098] or sr & mask != (cc & 16) | flags:
            errors.append((case, row))
    print(label, len(cases), len(errors), errors[:1])
    if errors:
        raise ValueError("differential mismatch")
