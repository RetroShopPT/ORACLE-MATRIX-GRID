# Supplied-PC numerical trace: direct versus decomposed

Scope: arithmetic contract of a v42 exercise, not cycle-accurate M68K execution, instruction decoding, prefetch, or the real PC base of any branch instruction. The input explicitly supplies the PC after fetch.

A low byte is an **unsigned** integer in [0,255]. For example, 0x7F means +127; 0x80 means -128; 0xFF means -1. Add that signed value to the supplied PC and wrap modulo 2^24. At PC 0, byte 0xFF gives 0xFFFFFF; at PC 0xFFFFFF, byte 1 gives 0. Those are illustrative boundary controls, not measured holdout examples.

The independent C17 oracle and Python implementation agreed on 4,224 inputs (128 generated candidate inputs and 4,096 boundary controls). The C oracle uses signed 64-bit arithmetic and explicit boundary corrections. Four Python test methods pass with ordinary and optimized interpreters, alongside the 15 earlier regression tests.

## Experimental local evaluation

One already-pinned experimental adapter (Qwen2.5-Coder-1.5B-Instruct, NF4, fresh v42) was compared with itself under two prompt contracts. Same 24 unseen full canonical PC/displacement pairs, 12 positive and 12 negative; all 180,000 rows across three known v42 banks, the preceding frozen panel, and 60 practice entries screened for relevant branch keys. This does not establish exclusion from all curricula or pretraining, nor prove each individual operand unobserved. The private holdout seed and rows are not published or admitted to training; this lab's example seed differs.

| Metric | Direct final PC | Model predicts byte + exact tool |
|---|---:|---:|
| Exact pairs | 0/24 | 1/24 |
| Positive | 0/12 | 1/12 |
| Negative | 0/12 | 0/12 |
| Invalid output | 0 | 0 |
| Paired wins / losses (assisted) | - | 1 / 0 |
| Sum of six batch durations | 12.13 s | 6.94 s |

Four prompts per batch, alternating order, greedy decoding, max 16 new tokens, same weights/runtime/node. Times include tokenization to decoding, not cold model load, TTFT, or production request latency. The direct answer copied the input PC in 21/24 cases. At the intermediate byte the first divergence was wrong sign in 10, wrong magnitude given the correct sign in 13, and correct in 1. The deterministic full-input tool returned 24/24. This is **not** a model learning gain. The small assisted advantage is insufficient to recommend a production change; the principal verified bottleneck is byte extraction, not final addition alone. Next investigate a representation with executable intermediate values on a disjoint panel, without repeating answer-only training or changing active curricula/gates.

No training, routing change, model promotion, or deployment.
