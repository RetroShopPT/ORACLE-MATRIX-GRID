# M3 automatic dispatch pilot

Python 3.10+; use an isolated work directory and a private, authenticated Tailscale network. Never expose the coordinator publicly. The coordinator belongs on Windows or Linux; an explicitly enabled Raspberry Pi can coordinate lightweight work. The portable Mac never coordinates. Each worker needs its own locally provisioned secret key file, and the coordinator certificate must identify its private IP in its SAN. Keep keys and runtime databases outside Git. Follow grid_agent.py key format and permission checks. Restrict network ACLs to enrolled devices.

From the worker directory, substitute actual private paths and addresses:

    python grid_auto.py serve --db /private/queue.db --bind 100.x.y.z --cert /private/server.crt --tls-key /private/server.key --node windows-01=windows_compute=/private/win.key --node pi-01=pi_service=/private/pi.key
    python grid_auto.py enqueue --db /private/queue.db --kind hash_probe --id pilot-hash-001
    python grid_auto.py status --db /private/queue.db
    python grid_auto.py worker --server 100.x.y.z --ca /private/ca.crt --key /private/pi.key --node pi-01 --role pi_service --work /private/work --loop

On Windows use Windows paths, role windows_compute and its own key; optional trusted absolute --compiler and --oracle-root enable fixed compile or arithmetic inference probes. Place Windows data and model storage on E:. Linux uses linux_compute. A Mac worker requires explicit --oracle-root, actual resource guardian approval and explicit --allow-mobile-fallback on the queued job. No new Mac weights. Raspberry Pi OS / Linux on Raspberry Pi is detected through device-tree; the Pi service worker only runs the fixed hash probe with >=1 GiB free disk and >=128 MiB available RAM. Optional Pi coordinator requires --pi-coordinator consistently on its database commands. Use OS service supervision only after live enrollment and approved testing; the worker loop is opt-in.

The queue uses authenticated fresh heartbeats, role eligibility, persistent leases, idempotency IDs and bounded retries only for safe hash/dataset probes. Expired compile/inference jobs require manual review. This is a fixed-probe pilot, not arbitrary job execution, distributed training, or a production service. No cross-host deployment, real Pi test, or private network enrollment is implied by loopback tests.
