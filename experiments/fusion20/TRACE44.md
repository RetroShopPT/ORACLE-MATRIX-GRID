# Exact MC68000 v44 trace route (experimental)

Hypothesis: recurring numeric errors in technical model evaluation can be avoided for a narrowly defined, independently verified single-instruction grammar. The opt-in batch extension handles MOVE.B, ADD.B carry, SUB.B borrow, TST.B N, EXT.W, SWAP, LSR.W carry, big-endian aligned MOVE.L, ROL.B and AND.W. It rejects out-of-range operands and unsupported or augmented strings, then delegates to the existing resolver; it does not infer general machine state, parse programs, or replace a model.

Windows experiment, 21 December 2026:
- Reconstructed the fresh v44 candidate's 80/10/10 batch and verified the report's bank, batch and split fingerprints. Generated 100 new synthetic inputs (ten per form), all unique under the operand projection, zero projected matches to that candidate's 100 rows. This is **scoped to the candidate**; not proof of independence from all historical curricula or base-model pretraining.
- Same local batch path: previous resolver **0/100** (100 unresolved); new resolver **100/100**, no errors. Both previous practice packs still 60/60; 100 requests deferred with pause callback.
- Independent compiled C arithmetic reference agreed in **2,220/2,220** cases, including boundary values and random operands. Eight invalid inputs rejected; seven Python unit tests passed.
- Ten warmed paired repetitions (100 rows each): previous median 1.2105 ms, candidate 1.185 ms. The difference is small and not evidence of faster interactive chat. The cold comparison includes import overhead. These are deterministic lookup results, not inference, fine-tuning, or general response-accuracy results.
- No exercise pack archived or fed to training; no model promotion, no production gateway changes, no runtime dependencies installed. Candidate tested in a separate local folder. Existing routing remains unchanged.

To reproduce on the Windows tree, place the three trace44 source/reference/verification files and test in an isolated folder under oracle-fusion with the existing trace_tool.py and fusion20.py from the same branch. Run `python -B test_trace44.py`, then `python -B verify_trace44.py PATH_TO_FRESH_V44_REPORT` with the installed local compiler, existing curriculum and practice packs. The benchmark does not persist the heldout rows or expose prompts from local training reports.

Next: validate the adapter itself on an untouched heldout set under the shared XLD lock, and evaluate the opt-in rule against Morpheus's actual gateway path before any production integration. Keep the 60 practice rows as practice-only; do not use the generated benchmark to train a model.
