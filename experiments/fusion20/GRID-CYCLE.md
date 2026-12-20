# Windows JetStream concurrency check

Run grid_cycle.py alongside the JETSTREAM.md dependencies under oracle-fusion,
with the existing OLIE environment and resource guard. This is a Windows
regression test for a temporary broker, using two local clients and synthetic
integers only. The batch size varies from 8 to 24 by five-minute slot.
One client disappears before acknowledging. The other recovers the job.
A late duplicate insert must leave the committed result unchanged.
No remote transport, real Mac dispatch, model training or code edits.

On Windows the limited interactive task ORACLE-Fusion20-GridLab runs every
five minutes while the account is signed in. IgnoreNew and a file lock
prevent concurrent checks, and completed slots are skipped. Pauses, resource
checks and the local inference marker can defer work. Local cycle logs rotate
after seven days. The watchdog timeout is two minutes.
Disable or unregister this task to stop the checks. No system service changes.
First direct test: 10 jobs, one recovered, one late duplicate rejected, zero pending.
