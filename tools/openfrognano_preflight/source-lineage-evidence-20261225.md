# OpenFrogNano: official source lineage preflight (2026-12-25 UTC)

**Scope:** metadata and synthetic tests only. No weights downloaded, model loaded, dataset admitted, production changes or promotion.

The upstream snapshot pin from the prior preflight is `6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af`. The pinned community Q4_K_M release `fda227e0ccd4001a834356b3fa1503e922532ed0` was recorded on 5 December; the selected official README revision dates to 7 December. Timestamp alone cannot establish or disprove weight identity. Querying the immutable HF API (blobs=true) for the initial weights upload on 3 December, the 4 December revision and the 7 December pin shows all 12 selected conversion/license inputs have identical advertised sizes and content identities (36/36 checks, 9,101,618,180 bytes in total, not downloaded). Both safetensors shards are bound by SHA-256; regular Git blobs use Git blob SHA-1, and tokenizer.json is LFS SHA-256. The current model card declares Apache-2.0 and the license blob is identical across the three sampled revisions; the early card has no license metadata.

The pinned community layout JSON and tensor-type map exist; the layout names llama.cpp b12969 and a generator commit, but references an intermediate BF16 GGUF/imatrix rather than an immutable original source revision or original shard digests. The advertised Q4 artifact has a pinned SHA-256, which identifies the bytes, not the derivation. Two other community candidates inspected (mradermacher static and i1) also declare the base repo but do not supply a source revision in their pinned cards. **No community artifact receives download clearance on this evidence.** Sampled history is not proof of what weights were used by another party. Do not equate release date, repo name, model card or quantization recipe with a reproducible chain of custody.

## Synthetic regression
Compared with a deliberately weak source-repository/revision and shard-name/size comparator (not a claim about the existing full preflight), the new checker improved 8/38 to 38/38 expected decisions. Changes to content digests, LFS size, tokenization/configuration, duplicate or unrecognized files, license/architecture, and absent inputs are rejected. Documentation-only changes and absent early card metadata do not fail input equivalence. Windows: 50/50 unittest groups including previous tests, 0.897 s. Separate sandbox: 46/46 groups (no separate preflight groups installed), 0.068 s. Actual pinned HF metadata checks: 36/36. No speed/quality conclusion for the model.

Next: qualify a local conversion from the official immutable inputs, using a pinned llama.cpp converter and quantizer, resource budget and isolated dependencies; verify all input bytes and applicable license terms before invoking the converter, and record output identity. This is a different artifact from the community custom layout. No original weights should be downloaded until a compatible isolated conversion path and resource gates are validated. Keep the stable model unchanged. Text-only evaluation should not acquire a multimodal projector unnecessarily.

Public sources:
- https://huggingface.co/Tiiny/OpenFrogNano-4B/tree/6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af
- https://huggingface.co/Tiiny/OpenFrogNano-4B/tree/5b37bff6df18e141bc5ec13cf9c223410ed46941
- https://huggingface.co/Tiiny/OpenFrogNano-4B/tree/5a7c0ef84e93badfcc058ffd8f0ccb87ae11791f
- https://huggingface.co/bartowski/Tiiny_OpenFrogNano-4B-GGUF/tree/fda227e0ccd4001a834356b3fa1503e922532ed0/layouts
- https://huggingface.co/mradermacher/OpenFrogNano-4B-GGUF/tree/63c4c28017385fb43f91cd63508d0522784f7765
- https://huggingface.co/mradermacher/OpenFrogNano-4B-i1-GGUF/tree/a9800be2825f4c3ffc9d595c6d8d5ad31dc3ae25
