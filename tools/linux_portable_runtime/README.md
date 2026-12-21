# Portable Linux runtime pilot (experimental)

Run only on a dedicated, authorized Ubuntu node. This is a staged, user-owned prefix, not an installer for system packages or a network enrollment. It installs no system service and changes no firewall, user permissions, or production models.

## Setup

Copy the two reviewed Python files into a new private directory outside the checkout; create subdirectories `packages`, `runtime`, `models`, `datasets`, and `reports` with private permissions. Run `python3 -B prepare_portable.py`. It selects the current Ubuntu APT candidate of each fixed package, checks the downloaded .deb against the APT metadata SHA256, extracts into the prefix and records the versions. APT package metadata must come from the normal authenticated distribution repositories. Do not execute files after a failed preparation. Requires a 27 GiB free disk margin. No sudo required. Rollback: stop any processes created by the test and retain/remove only the isolated prefix.

For the optional local model smoke, inspect the official Qwen model card and license, acquire the single `qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` from the official Qwen repository at a pinned revision, validate SHA256/size against that revision's metadata, and place the verified file in the models directory. Tested public artifact revision `ebb2015119c907b064c512bf053e945850b5875f`, 491400064 bytes, SHA256 `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32`, Apache-2.0. No automatic download or authentication. This candidate uses AVX2/FMA/BMI2 Haswell backend; do not use on incompatible CPU hardware.

Run `python3 -B test_local_runtimes.py` with at least 3 GiB available RAM. It runs loopback-only NATS publish/subscribe and llama.cpp HTTP streaming using two CPU threads, limited 512 context and 12 generated tokens per prompt, then stops the owned processes. It measures startup, TTFT and total response time. A successful process exit does not mean model quality is sufficient: inspect the per-case correctness report. The local candidate got 2/3 simple prompts correct and is **not admitted** for production.

## Actual independent-node evidence

- Verified distribution package extraction: QEMU user-mode ARM64/M68K, ShellCheck, NATS Server, llama.cpp plus libraries.
- Compiled and ran 512 quarantined synthetic unsigned 32-bit vectors on native x86-64, QEMU ARM64 and QEMU M68K; all executable assertions passed, each architecture rejected a deliberately corrupted expected value. This is not a full ISA test or model learning.
- Dataset and exact generation seed remain local, separate split manifests, no global training-overlap assurance and no training authorization.
- NATS loopback pub/sub passed. The local model smoke executed real inference; no cross-host routing, training, or 24/7 service claim.
- Next: authenticated enrollment in the existing coordinator, isolated fixed-job transfer with evidence, resource-gated single-worker service and logoff/boot recovery validation. Do not create a second coordinator schedule. No secrets, logs, datasets, or private network settings in Git.
