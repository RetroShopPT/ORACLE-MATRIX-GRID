# Fresh adapter transfer: numerical v42

An accepted experimental score is not a promotion decision. This diagnostic restricts the comparison to a fresh adapter whose report, parent absence, artifacts, bank, exact batch and split hashes are verified. It uses strict paired scoring against the original base with the adapter disabled, identical prompt template, decoding settings, precision and batch size. Alternating evaluation order reduces systematic warm-up bias. No training or routing changes are involved.

The shared numerical families are canonicalized independent of domain prefix (e.g. a ring index is reduced modulo its capacity). This catches effective-operand exposure invisible to literal prompt deduplication. Choose disjoint cases against every locally validated v42 bank and practice prompts; reject duplicate keys, differing labels, missing results and unbounded outputs. Each family has contrasting numeric results; the signed branch cases include both signs. The original seed and selected evaluation inputs remain outside the repository and outside training. Unknown model pretraining, unqualified additional corpora and cross-representation aliases are not covered by this check.

`v42_reference.c` supplies an independently expressed, bounded integer oracle for the ten shared problem families. Its scope is the synthetic trace vocabulary, not hardware timing, general-purpose M68K instruction execution or commercial workloads. For example, adding signed 8-bit 0xFE to PC 0x000010 yields 0x00000E, not 0x00010E. For 16-bit carry-out with carry-in 1, adding 0xFFFF and zero yields 1, whereas adding 0xFFFE and zero yields 0. Counterexamples use these unrelated illustrative values, not the frozen holdout.

Run tests in isolation:

    python -m unittest -v test_v42_fresh_panel.py
    cc -std=c17 -O2 -Wall -Wextra -Werror v42_reference.c -o v42_reference

A positive paired difference on twenty examples is exploratory; it cannot establish a robust weight improvement by itself. Report wins and losses by family, invalid outputs, batch duration, and peak device allocations separately from tool correctness. Keep the existing acceptance/promotion policy unchanged.

A 20-case isolated validation (2027-01-02; 10 families, two cases each) found 4/20 for both base and fresh candidate, zero paired wins/losses, 1 vs 2 invalid outputs. All 20 labels matched the independent C oracle. The adapter's internal improvement did not transfer to this panel; no promotion is justified. The panel and private training artifacts are not published.
