# V45: fresh-adapter transfer probe (experiment)

This extends the menu-contrast and lineage research in PR #28. A fresh
experimental candidate reported internal validation and test scores of
2/10 → 4/10, each with zero reported regressions. Independently reconstructed
the exact 80/10/10 synthetic batch: the complete batch digest and all three
split digests matched the observed report. Results:

| Internal split | Exact prompt overlap with training | Selection questions | Semantic target/unordered-menu overlap | Menu-only lookup correct |
| --- | ---: | ---: | ---: | ---: |
| Validation | 0/10 | 7 | 7/7 | 7/7 |
| Test | 0/10 | 7 | 7/7 | 7/7 |

The selection task is independent of the displayed arithmetic operands.
Different strings/split hashes therefore do not establish independent
evaluation. This demonstrates a shortcut available to a lookup rule, **not**
that the adapter used it. Internal aggregate scores cannot disambiguate
selection and numerical execution gains. Do not promote or repeat training
on the basis of these scores.

The supplied generic design selects groups with no known target/unordered
menu overlap, covers all targets, and rotates each four-option menu so that
the identical ordered menu must support every answer position. On an
independent synthetic design fixture excluding the ten menu keys from two
reconstructed generations, it produces 48 cases across three groups, all
ten targets, with maximum menu-only accuracy 12/48 even given all labels.
The lookup learned on the exact candidate batch answers zero correctly,
while a target-aware deterministic selector scores 48/48. These are
fixture controls, **not** model performance. The unit test covers missing
variants, overlaps, duplicate IDs, wrong order and incomplete outputs.
The paired scoring reports gains/regressions separately by family and
refuses different or incomplete collections. The four test groups passed
on both the independent x86-64 environment and the local Windows runtime.

The actual local freeze attempt was refused by the existing lock before
dataset scanning or model loading. Thus the independent design is not an
admitted/frozen holdout. The private next step is to verify the candidate's
fresh lineage, full source bank, prior cleared packs and unchanged practice
hashes, then freeze unique evaluation-only menus and a pinned 20-case
numeric probe. Under an eligible shared lease, compare exact same base
revision with adapter disabled/enabled, no sampling, identical prompt,
batch size, decoding budget and strict completion. Report per-family paired
scores, regressions, latencies and peak memory. Do not infer native ARM64,
production Morpheus latency, or independent weight gains from this study.

Reproduce generic tests with Python 3, no dependencies:
`python -B -m unittest -v test_frozen_transfer` (in this directory).
No dataset rows, frozen seed, weights, private source, paths or configs are
published. No changes to training, gates, models, production, or coordinator.
