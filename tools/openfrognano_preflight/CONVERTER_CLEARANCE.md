# Converter clearance gate — 25 Dec 2026

Scope: official converter commit `7b923e60af99239b876f33c192b736623ab573cf`, candidate 28-wheel metadata lock SHA-256 `ff79346001bfd2976dfb81632278c207e34e63661b5c725dae18406374d4712a`. No package or model body fetched, no executable code from packages run, no production changes.

**Result: block the existing converter lock before installation.** OSV's public querybatch returned 29/29 results (including CPU-local and public version of torch). Revalidated 28/28 exact METADATA sidecars; 28 requests, 447,260 bytes, 1.688 s total qualification. 16 declarations eligible for later artifact verification only; 8 license-review-only blocks; 4 packages with advisory matches. 18 advisory IDs, 11 alias-linked groups. No claim that every vulnerable code path is reached by this converter, that any vulnerability was exploited, or that a result without an advisory is proven safe. License tags/classifiers are declarations, not license clearance; inspect actual license files and applicability before execution.

| Exact version | OSV evidence | Upstream constraint conflict |
|---|---|---|
| protobuf 4.25.9 | [GHSA-7gcm-g887-7qv7](https://osv.dev/vulnerability/GHSA-7gcm-g887-7qv7) | fixed 5.29.6 / 6.33.5 in the reported ranges; converter requires <5 |
| setuptools 81.0.0 | [GHSA-xmj3-9gf7-h52w](https://osv.dev/vulnerability/GHSA-xmj3-9gf7-h52w), [GHSA-h35f-9h28-mq5c](https://osv.dev/vulnerability/GHSA-h35f-9h28-mq5c) | reported fixes 84.1.0 / 83.0.0; torch requires <82 |
| torch 2.11.0+cpu | [GHSA-rrmf-rvhw-rf47](https://osv.dev/vulnerability/GHSA-rrmf-rvhw-rf47) | public-version advisory fix reported at 2.13.0; converter pins 2.11.0 |
| transformers 4.57.6 | [GHSA-p9cj-vqc4-6qf6](https://osv.dev/vulnerability/GHSA-p9cj-vqc4-6qf6), [GHSA-29pf-2h5f-8g72](https://osv.dev/vulnerability/GHSA-29pf-2h5f-8g72), other aliases in evidence | reported fixes reach 5.25.0; converter pins 4.57.6 |

Upstream master requirement files inspected on 25 Dec still contained the same dependency constraints (blobs `77df026c9a9cfda11fb562bbc60616957143a1cd` and `5f62ffee04624c2d2ff2b64fde63e57a234afb51`). The fixed-version events are advisory metadata, not proof of available compatible Windows wheels or complete remediation. No silent override. Next: qualify a separate compatible converter dependency lock from official artifacts or a narrower converter; independently test new versions against synthetic conversion and quantization, and preserve the existing runtime. If compatibility cannot be established, leave candidate blocked. Never bypass torch/transformers trust or execute remote model code.

Synthetic comparator that admits by pin availability alone: 1/7 correct; candidate classification: 7/7. Windows 72/72 tests (1.095 s); independent Python 68/68 (0.267 s). Actual metadata and advisory identifiers are in sanitized evidence. These are supply-chain decision tests, not model accuracy or learning.
