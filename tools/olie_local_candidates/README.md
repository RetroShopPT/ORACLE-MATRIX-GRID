# OLIE local candidates — reviewed experimental admission
Two public Apache-2.0 MLX 4-bit candidates, pinned by full revision and
file digests obtained from Hugging Face model API on 2026-12-17.
Qwen2.5-Coder-0.5B-Instruct-4bit: 289,598,875 bytes; Qwen3-0.6B-4bit:
351,383,618 bytes. The 3B Coder candidate has license metadata "other"
and is deliberately excluded until terms are reviewed.
No weights or provider output are stored in the repository.

Run in an isolated candidate checkout on the Mac; reference the reviewed
existing ORACLE checkout (not a copy of its state).
```sh
python3 local_candidates.py catalog
python3 local_candidates.py status --oracle-root /path/to/ORACLE
python3 local_candidates.py install --oracle-root /path/to/ORACLE --model Qwen2.5-Coder-0.5B-Instruct-4bit
python3 local_candidates.py benchmark --oracle-root /path/to/ORACLE --model Qwen2.5-Coder-0.5B-Instruct-4bit
```
Only proceed one model at a time. Downloads use a distinct bounded I/O
profile: normal macOS memory pressure, known swap below 6 GiB and growth
at most 128 MiB from admission, existing CPU/build/lease restrictions,
25 GiB disk floor plus existing buffer, 8 MiB/s rate limit and shared worker
lock. All non-swap guardian restrictions remain. Inference and training
retain the original heavy guardian and 2 GiB swap threshold.
No cloud inference, no private prompts, no model replacement, no promotion.
The 12 exact-answer probes cover arithmetic, bit operations, ARM64/NEON,
C++, Python, HDL, Metal concepts. They are not code generation/compilation
tests and must not enter training datasets. No real inference was performed
in the validation environment. A separate independent compilation benchmark
is still needed before promoting a model or adapter.
`python3 -m unittest -v test_local_candidates.py`
