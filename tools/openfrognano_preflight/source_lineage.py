"""Pin all official conversion inputs; distinguish history evidence from GGUF derivation.

Read-only metadata check. Does not authorize download, execute a model or admit a corpus.
"""
from __future__ import annotations

import json

SOURCE = "Tiiny/OpenFrogNano-4B"
REVISIONS = (
    "5b37bff6df18e141bc5ec13cf9c223410ed46941",
    "5a7c0ef84e93badfcc058ffd8f0ccb87ae11791f",
    "6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af",
)
# These are metadata pins, not local integrity measurements.
PINS = {
    "LICENSE": (11343, "git-blob-sha1", "1d5180a42f1c3383ba7c7bd0a50f0837ef0168df"),
    "chat_template.jinja": (7756, "git-blob-sha1", "a585dec894e63da457d9440ec6aa7caa16d20860"),
    "config.json": (2692, "git-blob-sha1", "02fc3eac773194d1c84debd73c90e5245f27e462"),
    "merges.txt": (3353259, "git-blob-sha1", "a494e019ca1502219fd0128658b979e5f05ae8e8"),
    "model-00001-of-00002.safetensors": (5187840624, "sha256", "ff4e62a7b841be35b87aaf31ae43021c7f1ab53be5da6a2d28fb9c8ca533480b"),
    "model-00002-of-00002.safetensors": (3890788080, "sha256", "1f62eaa4920dd4a0ee032d28a11e2b2bccd44b28bf4f3b2d32633a3ee825f71e"),
    "model.safetensors.index.json": (66200, "git-blob-sha1", "a69aebcaf5693ceb708db18c38860affd36efc55"),
    "preprocessor_config.json": (390, "git-blob-sha1", "2ea84a437d448ff71b08df68fdd949d5cc4ebb64"),
    "tokenizer.json": (12807982, "sha256", "5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42"),
    "tokenizer_config.json": (16710, "git-blob-sha1", "eda48d3e75a8e59a8479ee4ec8b37f76e711d9c1"),
    "video_preprocessor_config.json": (385, "git-blob-sha1", "3ba673a5ad7d4d13f54155ecd38b2a94a6dac8fe"),
    "vocab.json": (6722759, "git-blob-sha1", "0aa0ce0658d60ac4a5d609f4eadb0e8e43514176"),
}
IGNORED = {".gitattributes", "README.md", "assets/benchmark_overview.png", "assets/training_dynamics.png"}

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def equal_int(a, b):
    return type(a) is int and a == b

def check_revision(doc, rev):
    require(isinstance(doc, dict) and doc.get("id") == SOURCE and doc.get("sha") == rev, "identity")
    if rev == REVISIONS[-1]:
        require(isinstance(doc.get("cardData"), dict) and doc["cardData"].get("license") == "apache-2.0", "license")
        require(doc.get("config", {}).get("architectures") == ["Qwen3_5ForConditionalGeneration"], "architecture")
    rows = doc.get("siblings")
    require(isinstance(rows, list), "siblings")
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and isinstance(row.get("rfilename"), str), "row")
        name = row["rfilename"]
        require(name not in seen, "duplicate")
        seen.add(name)
        if name in IGNORED:
            continue
        require(name in PINS, "unexpected_input")
        size, algorithm, digest = PINS[name]
        require(equal_int(row.get("size"), size), "size")
        if algorithm == "sha256":
            lfs = row.get("lfs")
            require(isinstance(lfs, dict) and equal_int(lfs.get("size"), size)
                    and lfs.get("sha256") == digest, "lfs_pin")
        else:
            require("lfs" not in row and row.get("blobId") == digest, "git_blob_pin")
    require(PINS.keys() <= seen, "missing_input")
    return len(PINS)

def qualify_history(docs):
    require(isinstance(docs, list) and len(docs) == len(REVISIONS), "revision_count")
    matched = sum(check_revision(doc, rev) for doc, rev in zip(docs, REVISIONS))
    return {"source_inputs_per_revision": len(PINS), "source_input_metadata_pins_matched": matched,
            "source_input_bytes": sum(p[0] for p in PINS.values()),
            "source_revision": REVISIONS[-1], "source_inputs_consistent_in_sampled_revisions": True,
            "source_files_locally_verified": False, "community_derivation_verified": False,
            "community_download_clearance": False, "local_conversion_executed": False,
            "inference_approved": False}

def live():
    from preflight import fetch_json
    docs = [fetch_json(f"https://huggingface.co/api/models/{SOURCE}/revision/{rev}?blobs=true")
            for rev in REVISIONS]
    return qualify_history(docs)

if __name__ == "__main__":
    print(json.dumps(live(), sort_keys=True))
