# OLIE 5.6 Windows pilot

Install beside validated OLIE 5.5 as olie56. Use the same Windows Python venv, LLVM and trusted snapshots. Obtain test_hello_vc and util_muldiv_vc from https://github.com/cnvogelg/amitools/tree/cc4d576565acd0d41d5819daadcedc8f673f5713/test/bin per upstream terms. Store locally under their original names. SHA256 is checked before use. No guest binaries or third-party engine sources included.

Run run56.py then install.py once. This chains the test after the v5.5 cycle within the existing limited S4U task. Place PAUSE in olie56 to disable. Compare cycle.pre56 before reverting. report.json is written atomically on success. Check its time as well as task exit code. Delete fixed.exe to force all builds after compiler changes. The stock reference and production emulator stay untouched.

## DIV overflow
Motorola M68000 Family Programmer's Reference Manual, DIVS and DIVU, pp. 4-93 and 4-97, https://www.nxp.com/docs/en/reference-manual/M68000PM.pdf. For quotient overflow with nonzero divisor, destination stays unchanged, X preserved, V set, C cleared. N/Z undefined. Keep raw differences separately. Only the two 16-bit divisor Dn handlers in a temporary local Musashi build are patched. Not a general upstream fix. No zero-divisor or exception claim.

Seed 20807. 288 overflow inputs including all 32 initial CCR patterns for INT32_MIN / -1. Stock Musashi had 160 defined mismatches, including 128 carry and 32 signed extreme cases. Moira had 216 raw differences, zero defined mismatches. NEO original, candidate, corrected Musashi and Unicorn ARM64 had zero defined mismatches. Stats triplet is normal mismatches vs original, raw overflow differences vs original, defined overflow violations vs manual.

## ARM64 and Amiga scope
18 additional register forms ADD SUB CMP AND OR EOR at 8/16/32 bits plus DIVU/DIVS. 512 normal cases per form, 10240 total. Fixed D0/D1, A0/A1, PC and CCR compared. Unicorn, no native ARM timing. Normal division inputs are limited to small positive operands.

Pinned VBCC HUNK binaries, entry main offset 0x3d4, HUNK_RELOC32SHORT relocation, simulated library vectors in a bounded 8 KiB guest memory. Both NEO builds return through the expected sentinel. Exercise OpenLibrary success and failure. test_hello_vc checks the test library call, not rendered output. util_muldiv_vc checks argument 5 passed for printing after a stub uses DIVU.W for 10/2. No full OS startup, chipset, ROM, game or real library coverage.