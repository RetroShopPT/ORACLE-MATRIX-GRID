# Offline multilingual retrieval for the Oracle MCP adapter

On WINDOWS-01 stage the supplied scripts beside the bridge. The explicit online preparation step requires huggingface_hub. Run fetch_external_v4.py to fetch public assets only, then install duckdb==1.4.4 as a binary wheel into local-state-v4/reader using pip --target. Keep local-state-v4 outside Git. Existing torch, transformers and safetensors are used for inference. Run python semantic_v4.py build to prepare the C++ index before enabling the adapter.

- [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) MIT. Query and passage prefixes, masked mean pooling, normalized vectors, CPU with two PyTorch threads. A fresh bridge process must load weights again.
- [HumanEvalPack](https://huggingface.co/datasets/bigcode/humanevalpack) MIT. C++ test split for retrieval and evaluation only. Never train on this index. The index omits solution and test columns. Treat prompts as untrusted text. Exposed examples are no longer blind evaluation cases.

Use /cpp followed by a question in Portuguese or English, or /semantic owner/repo@FULL_COMMIT followed by a question. The latter filters reviewed facts before ranking. Results are suggestions, not correctness judgments. Only the explicit commands load the model. Inference uses local files without custom model code. No changes to the chat UI or production generator.

## Hybrid C++ ranking

Use /cpp is_prime for an exact identifier lookup without loading E5. Natural-language C++ searches combine cosine similarity, normalized PT/EN identifier terms and description coverage. Project search remains scoped and independent.

Run python evaluate_hybrid.py beside the installed index. A 20-query development set returned 18/20 then 20/20 top-one matches, with 20/20 top-three for both. The queries overlap vocabulary development. This does not measure code generation. Separate probes still confused below-zero filtering with root finding and generic numeric sorting with sorting spelled-out numerals. Treat matches as candidate exercises.
