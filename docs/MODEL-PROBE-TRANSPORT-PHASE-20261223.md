# Model probe: preserve the transport boundary (23 Dec 2026)

This is experimental diagnostics, not a production change or a model-quality gain.

## Real observation before the patch

Pinned model-only protocol 4 with the frozen 24-case M68K/ARM64/programming/PT suite, Ollama 0.40.23, Llama 3.1 8B Q4_K_M, 1024 context, temperature 0, 96 predicted tokens. The existing shared lease and cold resource gate passed (6815 MiB free VRAM, GPU 55.2 C, 0% utilization, 14631 MiB available RAM). One model request interrupted with `TimeoutError` after 30031 ms; zero cases admitted. Both endpoints subsequently reported no resident model. The prior checkpoint was preserved; an isolated SQLite copy was used. No retry, inference policy change or model promotion. The earlier unpaired Qwen report was 4/24 exact; it cannot be compared against a failed request. The transport phase of the real failure is unknown. Timeout alone does not establish slow model load, a connection error, or poor model accuracy.

## Candidate

Record the local API boundary at failure: opening a response (connection and/or header wait), reading its stream (including incomplete content), finalizing the response, or a missing terminal marker. Unknown/legacy phase stays null; no raw exception message, case identity, prompt or answer is added to the diagnostic. The same 30-second per-operation HTTP timeout, no-retry behavior, strict residency protocol, checkpoint scoring and uncertainty semantics remain unchanged.

On Windows, staged copies of the previous and candidate code used the same six synthetic regressions. All six failed on the previous implementation (no phase field); all six passed with the candidate. Existing tests: 59/59 passed before and after the patch (65/65 including the new tests). Three completed cases were preserved in each of five failure scenarios; the fourth request was never admitted or retried. The sixth test rejects malformed phase strings/types and prevents disclosure. Same mock route and fault injection for both implementations. These are diagnostic tests, not model accuracy or latency benchmarks.

The real TimeoutError triggered this improvement; it predates the patch and must not be retroactively assigned a phase. Next eligible experiment: inspect bounded, redacted backend timing/phase evidence before considering a cold-load timeout policy change. If the experiment remains blocked, prioritize independent evaluation of other candidates within approved resource gates. No deployment, no change to the live routing, no training admission.
