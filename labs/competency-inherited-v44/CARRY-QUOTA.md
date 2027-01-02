# NEO — M68K ADD.B carry-only boundary capacity (29/12/2026)

One diagnostic hypothesis: a proposed four-stratum, six-per-stratum
evaluation-only quota should count operand exchanges as the same exposure
for ADD.B **carry-only** questions. This is a new diagnostic scope, not a
replacement for the previous 20-case or 24-case benchmark, and does not
change any active curriculum or gate.

The ordered baseline and commutative candidate count exactly the same
32,896 representatives (0 <= a <= b <= 255), excluding all recognized
source keys. A separate direct enumeration tests membership in both
orientations without canonicalizing the source. Stratification uses the
unbounded low-byte sum: below 255, equal to 255, equal to 256, above 256.
The carry bit is set exactly when the sum is at least 256. This
equivalence must not be extended to full destination results, subtraction,
or other flag semantics without a separate proof.

## Measured, local Windows CPU, read-only isolated staging

The pinned inherited experimental lineage comprised 11 generations,
with 880 training, 110 validation and 110 test presentations regenerated
and verified. Its independent root evaluation was not matched; the strict
verifier continued refusing. Other sources were a 30,000-row prospective
bank, two practice packs (60), two previous frozen evaluation pools (78),
20,000 M68K rows from two older banks and 1,200 older dataset rows.
52,438 source presentations are not unique examples or proof of actual
training exposure. 20,200 older rows lack a recognized projection:
19,000 from the two older banks; 1,200 from the older dataset.
These are not treated as safe exclusions or automatically cleared.

| Stratum | Universe | Ordered remaining | Canonical remaining | False novelty removed |
|---|---:|---:|---:|---:|
| sum below 255 | 16,384 | 15,651 | 14,951 | 700 |
| sum equals 255 | 128 | 121 | 117 | 4 |
| sum equals 256 | 128 | 123 | 114 | 9 |
| sum above 256 | 16,256 | 15,520 | 14,847 | 673 |
| Total | 32,896 | 31,415 | 30,029 | 1,386 |

Independent enumeration agreed exactly. The known projections alone have
sufficient hypothetical capacity for six per stratum (12 carry, 12 no
carry), but unknown projections **block qualification**; no seeds, rows,
prompts, or answers were selected, saved or published. Neither the old
prospective capacity nor this diagnostic proves disjointness from pretraining
or all potential authorized sources. The new code has no admission/selection
API.

57/57 tests passed in isolated Linux x86_64 and Windows x64, including
8 new tests (65,536 ordered byte inputs against a bit-serial ripple carry
reference), 49 previous regressions, unknown-projection and family-scope
controls, and a fully exhausted stratum. The combined capacity scan took
93.25 ms on Windows; total guarded read-only diagnostic 10.646 s. These
are single-run CPU observations, not inference latency, speedup, or
GRID-dispatched work. No model evaluation, training, promotion, changed
gates, runtime installation, or production mutation.

Next: classify unknown legacy projections by verified grammar/provenance
using independently executable references; keep unknowns blocking, compare
on the same sources and retain the independent root anchor requirement.
A separate frozen holdout and controlled comparison require existing
leases, resources, complete exclusion authority and approval where the
benchmark policy changes. Rollback: discard this standalone experiment.
