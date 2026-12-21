# Public programming corpora on the Linux node

## Purpose and safety model

The Linux node mirrors four existing public Windows corpus revisions, not personal data or proprietary training material. `manifest.json` pins the source IDs, commit revisions and SHA-256 digests of the public files. `stage.py` downloads sequentially with a lock, a 15 GiB disk reserve, a 5 MiB/s rate limit, atomic publication on digest match, and a pause marker. All data remains in `raw-quarantine`; no record is eligible for training. Existing verified files are reused; mismatched existing files are preserved. No new scheduler or model changes.

Run in an isolated user directory (Linux, Python >= 3.11, curl):
```sh
python3 -m unittest -v test_stage
python3 stage.py --root /path/to/isolated-corpora --manifest manifest.json
python3 -m venv /path/to/audit-venv
/path/to/audit-venv/bin/python -m pip install --only-binary=:all: pyarrow==27.0.0
/path/to/audit-venv/bin/python -m unittest -v test_audit
/path/to/audit-venv/bin/python audit.py --root /path/to/isolated-corpora --synthetic-root /path/to/existing-numeric-splits
```
Only use the pinned, reviewed public manifest. Audit records store count aggregates, not raw records. No execution of dataset content.

## Measured on Linux — 2026-12-21

All 10 files (6 data files and 4 dataset cards) matched the locally recorded Windows SHA-256; 1,169,722,945 data bytes, 693,701 rows. Baseline: none of these four exact public corpora existed on the Linux node. Download and hash verification: 228.20 s. Aggregate audit: 13.24 s. Tests: 9/9 staging and 4/4 audit on Linux. No additional model capability measured.

| Source | Rows | Status |
| --- | ---: | --- |
| CodeSearchNet Python | 457,461 | Train 412,178 / validation 23,107 / test 22,176; exact code and repository intersections zero between partitions. Individual source licenses require review. |
| CodeComplex | 4,517 | 258 distinct problem keys; group by problem before split; reference only |
| Magicoder OSS Instruct | 75,197 | Raw candidate |
| CodeFeedback Filtered Instruction | 156,526 | Raw candidate: 12,764 repeated exact query rows |
 
Magicoder and CodeFeedback share **29,623 exact normalized question keys**, leaving 189,336 distinct keys across those two sources. Different answers to identical prompts are not automatically equivalent. No semantic deduplication, per-record license review, or cross-check against the Windows private held-out corpus is claimed. The existing 512 numeric synthetic records retained their original 192/128/192 train/validation/test assignment, with zero exact input or ID intersections; numeric fields are not directly comparable with public code prompts. Do not mix public benchmark or synthetic held-out content into training.

## Independent references, staged separately

- [Musashi](https://github.com/kstenerud/Musashi) `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`: compiled in an isolated no-network sandbox; upstream add, sub, shifts tests passed.
- [Moira](https://github.com/dirkwhoffmann/Moira) `990e3d574a12bfed5d8c8a7868ca9afb371a2824`: static library compiled, upstream Fibonacci example passed.
- [VerilogEval](https://github.com/NVlabs/verilog-eval) `c498220d0a52248f8e3fdffe279075215bde2da6`: evaluation-only; Icarus simulation of known correct control gave 0/20 mismatches, deliberate wrong control gave 20/20 mismatches. Do not use benchmark answers for training.

Reference builds used a disposable directory and bubblewrap user namespaces with no network or private home mount, one compile job, a memory limit and bounded timeouts. Source trees remain intact. Torch CPU and ONNX Runtime CPU tiny deterministic calculation tests passed. Docker client installed but daemon access denied at current account; sandboxing does not depend on Docker. No production service restart, promotion, or version bump. Reboot recovery and actual distributed model training remain unverified.

## Next step

Select one specific pending M68K/ARM64 remediation for independent evaluation. Admission of programming candidates requires provenance, exact and near-duplicate screening against authorized frozen evaluation, compiler/test evidence, and separate splits. Linux inherits the existing Windows coordination; the present worker supports fixed probes, not arbitrary job execution.
