# Resumable ARM64 curriculum trial — 2026-12-21

One hypothesis: full training can complete by committing each optimizer step
and releasing the XLD lock between chunks, while preserving the original
validation baseline and a sealed final test. Same local Qwen coder NF4
recipe as prior interrupted trial, but a newly frozen curriculum, not replay.

200 generated synthetic rows, 140 distinct after projection deduplication
(84 train, 28 validation, 28 test). On the same raw pool, row-wise split
had 34/80 projected evaluation overlaps and 80/80 operation-group hits;
grouped split has zero known overlaps. Zero exact/projected matches against
30,000 legacy catalogue rows, 200 known candidate lineage rows, 140 prior
pack rows and 60 practice rows. Prior pack used only as deduplication index;
no old held-out model evaluation. Unknown base pretraining and historical
exposure remain limitations. Independent compiled C reference: 4,970 paired
operation checks, 90 distractor witnesses, 200 labels checked.

| Phase | Committed updates | Loop time (s) | Checkpoint time (s) |
|---|---:|---:|---:|
| Initial process | 14 | 16.328 | 5.331 |
| Resume from 14 | 28 | 16.750 | 5.483 |
| Resume from 28 | 42 | 16.719 | 5.311 |

All 42 updates completed across three XLD admissions, no committed updates
replayed, latest two checkpoints retained (41,42). Loop total 49.797 s,
checkpoint overhead 16.125 s (~384 ms/update); excludes baseline/candidate
generation, startup and identity checks. Remote command wall 204.88 s.
Previous interrupted run completed 24/42 without checkpoint; different
curriculum, so no direct speed comparison or causal quality claim.

Validation paired same 28 rows: **base 3/28, candidate 3/28**, zero gains and
zero regressions. Execution 0/16 both, selection 3/12 both. 25 wrong numeric
responses each (including incorrect option numbers). Generation 16.375 s
base, 17.828 s candidate; not a Morpheus service latency benchmark.
Candidate rejected, no final test read for inference, no promotion.
No demonstrated learning gain. Training loss is not evidence of mastery.
Five workflow tests plus 63 existing tests passed (68/68). Tested
baseline persistence, tamper rejection, terminal rejection and one-time
test gate. Full real process restart tested; machine reboot/power loss not
tested. Production and live scheduler unchanged.

Next: do not repeat same one-epoch answer-only approach. Investigate
numeric execution failure with a separately frozen error-focused curriculum:
decomposed arithmetic/bitwise reasoning and deterministic verified execution
tool route, compare exact answer accuracy and total latency independently.
Keep model-only evaluation separate from assisted tool accuracy. Prioritize
M68K CCR/ARM64 and preserve practice/test separation. MORPHEUS 2.0 is a
development designation; no release or version increase based on this trial.
