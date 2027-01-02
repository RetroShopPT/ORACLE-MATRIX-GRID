# MC68000 AND.W: verify the low-word transformation before scoring

Experimental only. The question asks for the **low 16 bits**, not the complete
D0 register or CCR. The complete register retains its old high word. Split each
word into two bytes and AND corresponding bytes, then recombine. Each provided
step must match independently; a correct last number does not prove a correct
derivation. Check the first divergence explicitly.

Example: D0=0xDEADAB56, D1=0x511F => low word 0x0116; the full D0 after AND.W
is 0xDEAD0116. Copying either operand, OR and XOR are distinguishable on suitable
contrasts. Do not diagnose the cause from a coincidentally matching number;
the synthetic panel rejects ambiguous values for these four error classes.

## Qualification (Windows, 2027-01-02)
- Original synthetic paired panel: 24 questions, 12 commutative pairs, new
  irrelevant upper words. Excluded 21,730 distinct projected operand pairs
  from three V44 generations, the supplied legacy banks and practice file.
  Zero intersections with that scoped projection. This is not a bound on
  unknown model pretraining or every other curriculum. No admission to training.
- C17 bit-by-bit independent final-result reference: 2,077 inputs, no divergences.
- 6 unit tests passed in regular and optimized Python.
- Same 312 synthetic trace records: final-answer-only baseline 120/312 correct
  classifications and 192 false accepts; step verifier 312/312, zero false
  accepts/rejects, all 288 injected first divergences located. These are
  **injected mutations**, not observed model failures. Per 312-item lot:
  baseline median 0.110 ms / p95 0.117 ms; trace checking 1.406 / 1.509 ms.
  The extra cost buys a stronger verification contract, not lower chat latency.
- Private panel and its seed are deliberately absent from this PR. No model
  was trained or evaluated; direct-vs-structured model generation remains
  pending under the existing resource/lease and lineage gates. No production
  policy, gate, version or adapter changed.

Run `python -B -m unittest -v test_and_word_trace` and optionally
`python -B -O -m unittest -v test_and_word_trace` from this directory.
Compile `reference.c` using an available C17 compiler and supply whitespace-separated
decimal pairs on stdin. The reference reports one decimal low word per line.
Tests use a separate public synthetic seed.
