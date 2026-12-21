# Local five-minute evolution coordinator

`cycle10.py` is a bounded local Windows coordinator. It runs with the existing installed venv and specialist curriculum, not with ChatGPT. Use the existing ORACLE-Fusion20-Evolution scheduled task rather than creating a duplicate. The task interval is PT5M, MultipleInstances=IgnoreNew, limited privilege and the existing interactive principal. An OS lock plus a 300-second slot prevents duplicated coordinator work. The original supervisor remains available and retains its shared XLD lock, protections and practice queue.

On each permitted cycle:
- read up to 80 recent completed specialist reports and the latest GridLab aggregate;
- choose one not-yet-audited accepted v44 M68K candidate by report hash; verify bank/batch/split fingerprints and compare exact-text versus projected-operand overlap over that 100-row candidate batch;
- recommend lineage review, overlap review or independent evaluation as appropriate; if no candidate is waiting, delegate to the existing practice supervisor;
- store one local cycle10-*.json per slot, without raw prompts or model promotion. Unavailable worker resources defer work; pauses and interactive demand take priority.

Windows validation: four coordinator unit tests passed; the first real manual cycle audited an 80/10/10 batch with zero recognized cross-split matches. The previously reported 3/10 to 4/10 model scores were read from its report, **not remeasured**. GridLab reported 10 jobs, one recovery, one rejected late duplicate, zero pending. The scheduler was updated reversibly with an XML backup. This establishes local cadence and evidence, not general self-programming, a new model quality gain, or operation after logging out. Existing fine-tuning and grid services have independent schedules. Keep infrastructure permissions unchanged and coordinate the hourly review and daily audit with this evidence.

21 December 2026: existing scheduler changed from PT10M to PT5M, keeping the same task, action, principal, IgnoreNew and OS lock. Slot duration changed to 300 s; the legacy filename prefix cycle10 is retained so previously audited candidate hashes remain visible. New records include interval_seconds. Four coordinator tests and six full evolution-lab tests passed on Windows. Configured cadence doubled (288 vs 144 nominal opportunities/day), not demonstrated learning throughput. The new schedule must be observed across subsequent real runs; no new model training or self-programming capability is implied.

Rollback: restore the immediately previous code and test from the local backup and restore the existing task repetition to PT10M using its saved task definition and authorized principal. No model or training data is touched.
