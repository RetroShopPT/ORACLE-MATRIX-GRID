# MC68000 integer division by zero — reviewed candidate (2026-12-20)

The existing local DIVU.W/DIVS.W reference deliberately deferred a zero divisor.
For explicit 68000 word-division operand queries only, this revision returns
a reviewed exception answer (vector 5), with no quotient or remainder. It does
not promise CCR values or post-exception processor state. The independent
emulators disagree on some flag values; the answer deliberately avoids them.
The existing pause flag, operand range checks, context restrictions and
nonzero calculation remain unchanged.

## Evidence on Windows

- 24 zero-divisor input rows (12 unique queries, each evaluated with two initial
  CCR values): exact lookup coverage 0/24 before, 24/24 after.
- Two separately built reference probes, Musashi and Moira: 24/24 each passed
  with vector 5 pointing to a distinct handler address (0x1400). Verified
  destination and operand registers remained unchanged and X was preserved
  in this register-source fixture. Other flags are not asserted.
- 50 nonzero queries: all 50 outputs identical to the previous lookup.
- 5 division unit tests and 2 Web policy tests passed. 22 original Web overflow
  requests plus 8 new zero-divisor requests passed with inference disabled.
- Local candidate only; the previous shared runtime and live chat are unchanged.
  No measured end-to-end speedup or model training. The 2.0 batch benchmark
  presently uses a zero-divisor input as a negative example; update that fixture
  to a genuinely unsupported query before integrating both candidates.

Reference: Motorola M68000 Family Programmer's Reference Manual, DIVS and DIVU
entries, [NXP manual](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf).
The test builds use existing locally reviewed Musashi and Moira sources (their
licences remain applicable). No upstream source is included in this branch.

## Reproduction

Use an isolated directory under the existing Windows `oracle-fusion` directory,
on the same machine with the established OLIE 5.3 and 5.5 local fixtures.

1. Copy the candidate `olie_div.py`, `test_div.py`, and `verify_zero.py` here.
2. Copy the reviewed installed pre-change module to `before.py` (equivalent to
   the source in PR #19 before this revision). Do not alter the installed module.
3. Run `python -B test_div.py` and use the existing OLIE venv Python to run
   `verify_zero.py`. The latter builds standalone probes with the existing
   toolchain, checks the local resource guard, and writes a synthetic report.
4. Copy the existing Web test prerequisites and local approved policy file from
   the PR #19 staging directory into this directory. Use the updated
   `test_web.py` and run `python -B test_web.py <absolute candidate module path>`.
   It checks the original overflow cases, the additional zero cases and uses an
   isolated listener. Keep the approved policy hash and logs local.

No restart, model substitution, automatic merge or permission elevation used.
