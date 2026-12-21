# Bounded local remediation — 21 December 2026

Existing five-minute coordinator calls the practice supervisor under the
shared XLD lock. Add at most one remediation action after practice checks.
No extra scheduled task. Respect pause and interactive markers before writes.

- Repair only synthetic practice-only labels when seed, domain, all original
  prompts, operand widths and row order exactly match deterministic regeneration.
  Independently compare every expected label against the existing trace tool.
  Preserve the 30 rows, metadata and ordering. Save original bytes to a
  content-addressed private backup, verify no concurrent change, atomically
  replace and revalidate; restore original bytes on post-check failure.
- Unrecognized provenance, invalid JSON, reference disagreements and priority
  changes block repair. Do not repair arbitrary input, clear locks, modify
  production models, enable disabled tasks or train automatically.
- If three recent candidates have no non-regressive improvement for a known
  weak scope, queue a deduplicated pending evaluation request for a different
  strategy (verified decomposition, deterministic reference, independent frozen
  holdout), once per domain/scope/signature. Do not replay rejected training.
- Hourly supervision reads requests and implements a measured isolated
  improvement. Requests are not a claim that the problem is solved.

Windows evidence: seven new tests including one injected wrong label
(29/30 -> 30/30), backup equality, refusal on changed prompt, inconsistent
reference, invalid JSON and pause, deduplicated one-action queue. Full
evolution-lab suite 13/13. Both live practice packs passed regeneration/
trace provenance (30/30 each), no actual live label changed. Installed
reversibly with prior evolution.py backup. Natural first remediation event
is pending until the next permitted coordinator cycle.

Limitations: this is a narrow verified data correction facility and a
learning issue queue, not autonomous arbitrary code repair, a model-quality
gain or a new training pipeline. Preserve holdouts and the existing queue.
