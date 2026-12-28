# Experimental NEO competency: M68000 ADDX/SUBX

This is an isolated deterministic candidate for **register-width arithmetic**.
It does not execute a 68000 instruction or modify a register file, memory,
exceptions, timing, production routing, datasets, or model weights.

## Diagnostic

The existing OLIE50 pilot at commit
`3115fba5a49d33c158706196cc89598f7415e045` only recognises ADD and SUB.
Its direct reuse for extended arithmetic would incorrectly ignore the input
X flag and the preceding Z state. The candidate abstains outside a strict
synthetic request form and delegates legacy queries unchanged.

For extended addition, add both width-limited operands and the input X;
for extended subtraction, subtract source and X from destination. The
outgoing X and C are carry for addition and borrow for subtraction (not
the ARM64 subtraction no-borrow convention). N is the result's sign;
V reflects signed-range overflow. Z remains set only if it was set on
entry and this result is zero. This last property enables chained
multi-precision operations.

Examples:
- ADDX.B SRC=0xFF DST=0 X=1 Z=1: result 0x00, XNZVC=10101.
- Same inputs with prior Z=0: result 0x00, XNZVC=10001.
- SUBX.B SRC=0 DST=0x80 X=1 Z=1: result 0x7F, XNZVC=00010.

Reference: Motorola M68000 Family Programmer's Reference Manual, ADDX
(section 4-13) and SUBX (section 4-183),
https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf.
Independent executable reference is an original C11 bit-serial
full-adder/subtractor using carry/borrow into and out of the sign bit.
It differs from the Python implementation's widened signed/unsigned arithmetic.

## Reproduction on a POSIX host

```sh
python -B -m unittest -v test_extended_ccr
python -B bench_extended_ccr.py --legacy /path/to/pinned/olie50.py
```

The latter checks SHA-256 of the separately supplied legacy source
before executing it in an isolated temporary directory with a generated
deterministic table. No network or private inputs used.

- Exhaustive byte: 524,288 pairs of operation/operands/X/Z.
- Wider edge/random: 33,344 comparisons; 557,632 total C/Python comparisons.
- 4,096 complete four-limb (64-bit) arithmetic chains independently checked
  against whole-integer arithmetic.
- Six new test methods passed; 389 original/negative route queries identical.
- The legacy deterministic table's 147,600 checks also passed.
- Same 768 distinct synthetic route queries, 15 alternated paired rounds:
  legacy 0/768 (768 abstentions) vs candidate 768/768 exact, zero abstentions.
  Entire batch P50/P95 0.566/1.900 ms vs 3.961/8.468 ms on x86_64.
  This is expanded coverage, **not an acceleration**; legacy did no work
  for these unsupported requests. No native GRID or Morpheus latency claim.

The C reference checks mathematical semantics, not bus state/timing,
memory predecrement, exception behavior or real silicon. Generated
evaluation inputs are never admitted to training; independent source
overlap clearance and real model-only vs assisted measurements remain
pending. Do not equate exact tool output with learning. No production
installation or promotion. Require existing lease and resource gates for
any native model evaluation and separate approval for production routing.
