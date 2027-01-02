# Experimental: pending closed-hour prefix

A previous oldest-first receipt derived the outstanding hours by dropping the
first **planned** hour before publication. A deferral or an interrupted
write may therefore conceal the oldest unfinished hour. The receipt is
not the source of truth for what has been durably published.

The standalone candidate derives the outstanding suffix of a complete
contiguous UTC window from separately pinned plan digests, independently
validated destination readbacks, and receipt claims. A claim alone cannot
advance the cursor. A matching readback can recover a publication even if
the process stopped before recording its receipt. Sparse, foreign,
malformed or conflicting evidence is rejected rather than overwritten.
The caller must validate the plan and destination contents under existing
ownership/lease and resource gates; this helper does not grant authority,
read files, write files, change a gate, or replace the replay verifier.

## Reproduction (synthetic only)

```sh
python -B -m unittest -v test_hourly_pending_prefix
python -B bench_hourly_pending_prefix.py
```

All inputs are generated, using UTC windows crossing midnight/year
boundaries, every planned/readback/receipt prefix up to 16 hours
(4,844 distinct valid combinations). The expected answer is the complete
window minus independently verified readbacks; the baseline drops the
first planned hour unconditionally. Fifteen alternated rounds on the same
inputs:

| Metric | Baseline | Candidate |
|---|---:|---:|
| Exact outstanding suffix | 272/4,844 | 4,844/4,844 |
| Incorrectly omitted pending hours (sum) | 152 | 0 |
| Incorrectly retained published hours (sum) | 26,316 | 0 |
| P50 / P95 entire batch (ms) | 2.059 / 3.833 | 415.840 / 446.922 |

14 new tests passed, including adversarial cases; 29 existing scanner and
oldest-first regressions passed separately. The candidate performs real
validation and costs about 0.086 ms per valid case at the median on this
synthetic host. **Not a latency optimisation**; no native GRID throughput
or inference/learning claim. This is intentionally staged, not wired to
production; preserve actual custody, write-once publication, cooperative
cancellation, backups and the original gates. Native qualification of
shared scanning and replay under authorized lease is still required.

Example: planned hours 00–02 and zero readbacks => 00–02 remain; confirmed
matching readback of 00 only => 01–02 remain. An apparently successful
receipt claiming 00 without verified destination evidence yields a
validation error, not success.
