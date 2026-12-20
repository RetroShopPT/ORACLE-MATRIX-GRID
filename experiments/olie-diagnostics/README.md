# OLIE specialist output diagnostics

Recent ARM64 and Verilog trials returned 0/10 both before and after the
adapter. Existing reports retain scores but cannot distinguish malformed
outputs from incorrect numbers. This experiment adds aggregate-only
diagnostics to the existing evaluation path.

Seven categories count exact correct, non-exact correct, wrong numeric,
empty, hexadecimal syntax, other invalid format, and non-text outputs.
The existing parser decides numeric validity. A hex response is still a
format failure; this experiment does not grant credit or alter the
acceptance/promotion criteria. No prompts, raw model outputs or labels are
written by this diagnostic.

## Local verification, 2026-12-20

Windows: five new unit tests passed using the reviewed local
`curriculum.py` parser/scorer; seven existing curriculum tests passed.
A synthetic eight-response test preserves the original 2/8 semantic and
1/8 exact result while categorizing all eight. A second fixture verifies
the entire original acceptance report remains unchanged.
The actual worker candidate compiled and was installed reversibly under the
existing shared XLD lock, with the original backed up and hash checked.
No model execution was started by this experiment. The next normal
scheduled trial must confirm report collection and actual error categories.
No accuracy/latency gain asserted.

## Reproduce

Use an isolated directory directly below the existing
`olie-technical-v21` runtime. Copy these files there.
Set PYTHONPATH to the parent runtime and run:

```powershell
python -B test_diagnostics.py
python -B patch_worker.py ..\specialist_worker_v1.py candidate.py
```

From the parent runtime run `python -B -m unittest test_curriculum`.
The patch requires exact anchor matches, stages a separate file and
compiles it without importing the training worker.
For deployment, record SHA256 of the tested original worker and generated
candidate in the staging directory as `tested-before.sha256` and
`tested-after.sha256` (lowercase hexadecimal). Use the existing local venv
to run `install.py`. Do not bypass the shared worker lock or pauses.
Rollback using `rollback.py` under the same lock, only if the installed
candidate and backup match; this preserves the original backup and the
unreferenced helper.

The installed worker's report gains aggregate `output_diagnostics` by
phase (before/after) and split (validation/test). Use a new validation
experiment to decide whether to change the curriculum or output format;
do not optimize against the test split or promote a model solely on
diagnostics.

## First scheduled run after installation

At 22:25 Lisbon time on 2026-12-20, the normal M68K trial completed with
0/10 validation and 0/10 test both before and after the adapter. The new
aggregate diagnostics recorded 10/10 wrong numeric answers in validation
and 9/10 wrong numeric plus 1/10 other-format failure in test, unchanged
by training. No empty or hex-only outputs were recorded. This demonstrates
that the primary issue on this specific batch is wrong numeric results,
not merely formatting. The candidate adapter was not accepted. The next
experiment should compare a simpler staged arithmetic curriculum using
validation-only selection and independent holdouts.
