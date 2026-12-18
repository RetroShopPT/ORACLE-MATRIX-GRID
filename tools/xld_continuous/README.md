# XLD continuous specialist pilot
Windows and Linux only; Mac and Pi do not train. A small persistent experimental classifier learns synthetic byte carry and borrow in rotating non-overlapping training shards. Validation and independent audit partitions never train; audit is reused over time, so it is not an unlimited blind final test. No production model or LLM is promoted. The candidate must improve validation and not regress on the audit. State and bounded event history are SQLite, not Git. No network, private data, arbitrary commands or new packages. Four attempts per UTC day, one-hour cooldown, CPU <=50%, >=2 GiB available memory, disk floor 40 GiB Windows/25 GiB Linux. A crash pauses for review; three failed attempts pause. Existing Windows XLD GPU pilot is preserved; pass its worker.lock as --shared-lock to avoid overlap.

Windows: install the two Python files on E:, use a limited Task Scheduler principal with tick every 15 minutes, start when available, ignore duplicate instances; resume explicitly. State remains on E:. Linux: install in a dedicated local directory, create state with owner-only permissions; run python3 xld_continuous.py resume --root /path/state. Example user systemd timer below, adapt paths and use lingering only with administrator approval. No Linux machine is asserted enrolled.

    [Unit]
    Description=XLD bounded continuous specialist
    [Service]
    Type=oneshot
    ExecStart=/usr/bin/python3 -B /path/xld_continuous.py tick --root /path/state
    TimeoutStartSec=90
    Nice=10
    NoNewPrivileges=true

    [Unit]
    Description=XLD periodic resource-gated tick
    [Timer]
    OnBootSec=5min
    OnUnitActiveSec=15min
    Persistent=true
    [Install]
    WantedBy=timers.target

Stop/pause: disable the timer or scheduled task and run pause. Inspect status for checkpoint revisions and recent metrics; a completed CPU specialist is not general intelligence or LLM fine-tuning. One service per dedicated host; do not start WSL duplicate compute against the same physical host. Network enrollment and automatic remote dashboard ingest remain separate gates.
