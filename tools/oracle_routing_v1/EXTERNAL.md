# Offline multilingual retrieval for the Oracle MCP adapter

On WINDOWS-01 stage the supplied scripts beside the bridge. The explicit online preparation step requires huggingface_hub. Run fetch_external_v4.py to fetch public assets only, then install duckdb==1.4.4 as a binary wheel into local-state-v4/reader using pip --target. Keep local-state-v4 outside Git. Existing torch, transformers and safetensors are used for inference. Run python semantic_v4.py build to prepare the C++ index before enabling the adapter.

- [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) MIT. Query and passage prefixes, masked mean pooling, normalized vectors, CPU with two PyTorch threads. A fresh bridge process must load weights again.
- [HumanEvalPack](https://huggingface.co/datasets/bigcode/humanevalpack) MIT. C++ test split for retrieval and evaluation only. Never train on this index. The index omits solution and test columns. Treat prompts as untrusted text. Exposed examples are no longer blind evaluation cases.

Use /cpp followed by a question in Portuguese or English, or /semantic owner/repo@FULL_COMMIT followed by a question. The latter filters reviewed facts before ranking. Results are suggestions, not correctness judgments. Only the explicit commands load the model. Inference uses local files without custom model code. No changes to the chat UI or production generator.
