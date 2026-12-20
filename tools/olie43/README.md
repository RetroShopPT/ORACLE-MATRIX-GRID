# OLIE 4.3 — local function lab

These jobs supplement the existing 4.2 numeric QLoRA worker. They use file-backed example retrieval and deterministic checks. They do not update weights, edit project sources, train on the reserved vectors or promote adapters. The machines run independently. A logged-in user session is required on each.

## Windows

Place functions43.py, test43.py and schedule43.ps1 alongside the deployed lab42.py, curriculum42.py and existing private guard modules in olie-technical-v21. Run test43.py using the existing venv. It compiles real C with mocked bad and corrected model replies and checks memory replay and syntax rejection. Register schedule43.ps1 once. Task ORACLE-OLIE-Functions-v43 runs every 23 minutes and respects the shared worker lock, PAUSE and existing admission gates. Busy attempts defer to the next trigger. Ollama must be local on 127.0.0.1 port 11435 with Qwen2.5-Coder 7B instruct Q4_K_M installed.

Each run selects a clock, byte swap or rotate contract. The model supplies a restricted three-expression body. The renderer emits a full C function with a fixed unsigned signature. Shifts are masked to 63 and divisors are positive constants or n (positive by contract). No raw model output is executed. Clock inputs are uint32 values with speed 1, 2 or 4. Only valid inputs are in scope. The other functions use the ORACLE 4.2 curriculum as oracle. GCC runs 96 development vectors and 64 new held-out vectors. Test failures quarantine the candidate without feeding test cases back. One retry can see development failures. Verified memory and authored references are fallbacks. Inspect source and used_prior in olie-specialist-c68k-arm64-v1/functions43/history.jsonl before attributing success to the model. Prior examples are included in later prompts for the same task.

## macOS

Put irq43.py, test_irq43.py and launch43.py under ~/.local/share/oracle-fusion/olie43. Run test_irq43.py and then launch43.py once with Python 3. The per-user job pt.retrobyte.olie43.irq runs on load and hourly. Create PAUSE beside the script to suspend. Existing C19 executables are pinned by digest. Review new builds before changing pins.

Each execution compares 192 IRQ3 records from NEO68K against Musashi and the default and precise Moira profiles. Nominal cycle counts are 116, 116, 72 and 116 respectively. State divergence blocks synthesis. The generated C helper reconstructs a register from four memory bytes. Clang tests byte order on 72 seeds in both modes and reserves 24 other seeds in both modes. The selected order persists in irq-memory.json. The negative test injects a reference mismatch into a temporary copy in memory. See irq-history.jsonl for outcomes.

Scope is the local AmigaRecompKit builds and ORACLE curriculum. The IRQ suite checks project binaries, not arbitrary Qwen functions. Windows and Mac do not sync examples. Only trusted, pinned project files and restricted generated programs are compiled. Temporary directories are not OS sandboxes.
