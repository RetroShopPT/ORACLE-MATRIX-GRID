# OLIE local scheduling on WINDOWS-01

The separate C68K task is disabled. The enabled Technical-v21 task already runs specialist_worker_v1.py followed by worker.py. Keep the two entry points mutually exclusive. No change to model promotion, training examples, locks, GPU limits or Guardian.

Stage the three v4 scripts under the existing oracle-fusion/oracle_routing_v1 directory. Run install_priority_v4.py first without arguments for preflight, then with --apply on the supported scheduler revision. The installer saves an exclusive backup. The next process loads the policy. To revert after checking for concurrent changes, restore the matching pre-v4 backup between workers. check_priority_v4.py exercises the installed scheduler with fake workers. audit_training_v4.py aggregates local evidence.

During 07:00–23:00 host time the scheduler returns after one rotation. A recent gateway log write or interactive chat defers work. After a specialist report the next training admission waits at least 60 seconds during daytime. The legacy worker backs off for one hour when it asks for new curriculum. A worker script update invalidates that delay. An active inference marker always takes precedence. Jobs already holding the GPU are not preempted. The gateway log timestamp is a proxy for activity and may include other writes.

The learning review observed 42 practice candidates, 36 verified and six deferred. The reported training permission was false. No practice replay or experimental adapter was automatically promoted. Offline checks and training are separate. Remote orchestration was used for installation and observation, not as the inference engine.

Observed 24 specialist reports (C 9, m68k 8, ARM64 7), 1860 optimizer updates, five saved experimental adapters, zero promoted. On 20 December 2026 the new task returned successfully with interactive_window. Live-v2 passed 3/3 in both single runs. Generated case 83.66 s with a running training job and 10.84 s during the new window. Reference cases 0.81/0.44 and 0.82/0.44 seconds. Different GPU contention, no sustained latency estimate.
