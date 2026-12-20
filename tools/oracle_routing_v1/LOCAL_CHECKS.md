# Windows offline regression checks

Stage these two files next to the installed bridge tests in oracle_routing_v1. From that directory run register_checks_v4.ps1 with the existing Windows runtime. The current user must be signed in. No remote model or background training is started.

Use python local_checks_v4.py status, pause, resume, enqueue, run or tick. Tick queues at most one check per UTC hour and drains one pending job. A crash before commit allows the read-only tests to run again. A failed result is retained. The Python audit hook is a diagnostic guard, not a network sandbox. Keep local-state-v4 private and out of Git.

To uninstall, unregister only ORACLE-Local-Checks-v4. Preserve local-state-v4 for history.