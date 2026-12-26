# Exact-answer token contract — evaluation-only

The earlier paired evaluator calls `terminal` then decodes the payload with
`skip_special_tokens=True`. This is a lossy operation: an emitted control
token before EOS can disappear, leaving an apparently correct integer.
This risks false acceptance in both arms of the V45 transfer experiment.

The proposed helper rejects any registered special token or padding token
inside the payload, keeping structural errors fatal and allowing padding
only after a valid terminal token. It counts generated tokens unchanged,
retains no malformed payload, and marks malformed answers incomplete rather
than aborting an otherwise structurally valid batch. The caller must pass
the tokenizer's full special-token inventory (including the backend's
registered special tokens), EOS IDs, and padding ID.

Offline Windows CPU test using the already installed tokenizer backend of
the pinned Qwen2.5-Coder-1.5B-Instruct revision (no model, weights or frozen
holdout loaded). The same tokenizer, synthetic token sequences and paired
exact scorer were used in both paths. The fixture injects each of the 13
nonterminal registered special IDs before and after each of three ordinary
numeric answers. It also checks the six normal EOS/padded-EOS cases and
three no-EOS cases.

| Metric (87 controlled cases) | Previous | Proposed |
|---|---:|---:|
| False accepts among 81 invalid cases | 78 | 0 |
| Valid cases accepted (of 6) | 6 | 6 |
| Correct classifications of protocol validity | 9 | 87 |
| Fixture P50 (ms, 32 alternating repetitions) | 0.832 | 0.942 |
| Fixture P95 (ms) | 0.875 | 1.033 |

The previously accepted invalid cases appear as score regressions in the
unmodified exact scorer, because they should never have been counted as
valid in the first place. Generated-token counts agree for every case.
These are intentionally adversarial tokenizer fixtures, **not** observed
model errors or model quality/latency measurements. The extra validation
cost is measured only at this CPU fixture scope. There is no inference,
training, admission, promotion, scheduler change or production deployment.
The private candidate evaluator remains isolated and syntax-checked only;
real comparison requires the existing lease/resource gates. The 68-case
frozen evaluation is not changed, regenerated, or used in the fixture.

Regression checks: six existing paired tests and seven new contract tests
passed on Windows and independent x86-64. Reproduce the generic tests in
this directory with `python -B -m unittest -v test_paired_run test_token_contract`.
Only generic source, synthetic tests and aggregate evidence are included.
