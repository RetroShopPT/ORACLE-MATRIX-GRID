"""Read-only network metadata qualification for the OpenFrogNano experiment.

Metadata is not artifact integrity, runnable compatibility or model quality.
No weights, model execution, server, credentials, or scheduler access.
"""
from __future__ import annotations
import json
import hashlib
import urllib.request
from urllib.parse import urlparse

SOURCE = "Tiiny/OpenFrogNano-4B"
SOURCE_REV = "6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af"
QUANT = "bartowski/Tiiny_OpenFrogNano-4B-GGUF"
QUANT_REV = "fda227e0ccd4001a834356b3fa1503e922532ed0"
MODEL = ("Tiiny_OpenFrogNano-4B-Q4_K_M.gguf", 2736583328,
         "f7768dcff3b1ae2db82f111a6d3495a63f0b06811c902ddd1e3f2d3f52717745")
DATASET = "Tiiny/OpenFrogNano-Tasks"
DATASET_REV = "24565069c61ed702fdb7c3dbcf89a51ca38f8a05"
MIN_TAG = "b12969"
STABLE_TAG = "v1.2.0"
TAG = "b13368"
MIN_COMMIT = "74e7f44650e264c311e777cd894e24f9847dc050"
STABLE_COMMIT = "7b923e60af99239b876f33c192b736623ab573cf"
POINTER_SHA = "751931f6bc040682f10b60f0878e94fb5b0d5d2f410098e70b830c18191aa755"
ASSETS = (
    ("llama-b13368-bin-win-cuda-12.4-x64.zip", 389543210,
     "3295675782a69300436556f588fc56c3bd09200c6c9a259aca1114c0bcd56654"),
    ("cudart-llama-bin-win-cuda-12.4-x64.zip", 391443627,
     "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6"),
)
MAX_META = 2 * 1024 * 1024

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def row_named(rows, field, name):
    require(isinstance(rows, list), "asset_list")
    hits = [r for r in rows if isinstance(r, dict) and r.get(field) == name]
    require(len(hits) == 1, "asset_missing_or_ambiguous")
    return hits[0]

def size_exact(value, expected):
    return type(value) is int and value == expected

def hf_identity(doc, name, rev):
    require(doc.get("id") == name and doc.get("sha") == rev, "identity_revision")
    require(doc.get("cardData", {}).get("license") == "apache-2.0", "license")

def qualify(source, quant, dataset, release, stable, minimum_cmp, stable_cmp, pointer):
    hf_identity(source, SOURCE, SOURCE_REV)
    hf_identity(quant, QUANT, QUANT_REV)
    hf_identity(dataset, DATASET, DATASET_REV)
    require(source.get("config", {}).get("architectures") ==
            ["Qwen3_5ForConditionalGeneration"], "source_architecture")
    require(quant.get("cardData", {}).get("base_model") == SOURCE, "base_model")
    require(quant.get("gguf", {}).get("architecture") == "qwen35", "gguf_architecture")
    name, size, sha = MODEL
    row = row_named(quant.get("siblings"), "rfilename", name)
    require(size_exact(row.get("size"), size), "model_size")
    lfs = row.get("lfs", {})
    require(size_exact(lfs.get("size"), size) and lfs.get("sha256") == sha, "model_lfs_pin")
    require(stable.get("tag_name") == STABLE_TAG and stable.get("draft") is False
            and stable.get("prerelease") is False, "stable_release")
    p = row_named(stable.get("assets"), "name", "nightly-tag.txt")
    pointer_url = f"https://github.com/ggml-org/llama.cpp/releases/download/{STABLE_TAG}/nightly-tag.txt"
    require(size_exact(p.get("size"), 7) and p.get("digest") == "sha256:"+POINTER_SHA
            and p.get("browser_download_url") == pointer_url, "stable_pointer_pin")
    require(pointer == (TAG+"\n").encode() and hashlib.sha256(pointer).hexdigest() == POINTER_SHA,
            "stable_pointer_bytes")
    require(minimum_cmp.get("status") == "ahead" and minimum_cmp.get("ahead_by") == 399
            and minimum_cmp.get("behind_by") == 0
            and minimum_cmp.get("base_commit", {}).get("sha") == MIN_COMMIT
            and minimum_cmp.get("merge_base_commit", {}).get("sha") == MIN_COMMIT,
            "minimum_ancestry")
    require(stable_cmp.get("status") == "identical" and stable_cmp.get("ahead_by") == 0
            and stable_cmp.get("behind_by") == 0
            and stable_cmp.get("base_commit", {}).get("sha") == STABLE_COMMIT
            and stable_cmp.get("merge_base_commit", {}).get("sha") == STABLE_COMMIT,
            "stable_ancestry")
    # The official stable tag designates this exact nightly artifact; the
    # nightly release itself deliberately remains marked prerelease.
    require(release.get("tag_name") == TAG and release.get("draft") is False
            and release.get("prerelease") is True, "runtime_release")
    for name, size, sha in ASSETS:
        asset = row_named(release.get("assets"), "name", name)
        expected = f"https://github.com/ggml-org/llama.cpp/releases/download/{TAG}/{name}"
        require(size_exact(asset.get("size"), size) and asset.get("digest") == "sha256:"+sha
                and asset.get("browser_download_url") == expected, "runtime_asset_pin")
    return {"metadata_ok": True, "source_revision": SOURCE_REV, "quant_revision": QUANT_REV,
            "model_bytes": MODEL[1], "model_sha256": MODEL[2],
            "dataset_revision": DATASET_REV, "dataset_admitted": False,
            "upstream_derivation_revision_verified": False,
            "runtime_tag": TAG, "stable_tag": STABLE_TAG, "minimum_tag": MIN_TAG,
            "runtime_commit": STABLE_COMMIT, "runtime_release_prerelease": True,
            "runtime_total_archive_bytes": sum(x[1] for x in ASSETS),
            "artifacts_verified": False, "runtime_executed": False, "inference_approved": False}

def no_duplicate_keys(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate_json_key")
        out[key] = value
    return out

def fetch_json(url):
    # All request URLs are fixed below. Do not follow redirects to a new host.
    allowed = {"huggingface.co", "api.github.com"}
    class SameHost(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            before, after = urlparse(req.full_url), urlparse(newurl)
            require(after.scheme == "https" and after.hostname == before.hostname
                    and after.hostname in allowed, "redirect")
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    require(urlparse(url).scheme == "https" and urlparse(url).hostname in allowed, "url")
    opener = urllib.request.build_opener(SameHost())
    req = urllib.request.Request(url, headers={"User-Agent":"NEO-metadata-qualification/1",
                                              "Accept":"application/json"})
    with opener.open(req, timeout=15) as response:
        payload = response.read(MAX_META + 1)
    require(len(payload) <= MAX_META, "metadata_limit")
    return json.loads(payload, object_pairs_hook=no_duplicate_keys)

def fetch_pointer():
    url = f"https://github.com/ggml-org/llama.cpp/releases/download/{STABLE_TAG}/nightly-tag.txt"
    class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u=urlparse(newurl)
            require(u.scheme=="https" and u.hostname in
                    {"github.com","release-assets.githubusercontent.com","objects.githubusercontent.com"},
                    "pointer_redirect")
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    with urllib.request.build_opener(ReleaseRedirect()).open(url, timeout=15) as response:
        return response.read(8)

def live():
    h = "https://huggingface.co/api/"
    # Query the exact immutable revisions; do not silently substitute main.
    return qualify(
        fetch_json(f"{h}models/{SOURCE}/revision/{SOURCE_REV}?blobs=true"),
        fetch_json(f"{h}models/{QUANT}/revision/{QUANT_REV}?blobs=true"),
        fetch_json(f"{h}datasets/{DATASET}/revision/{DATASET_REV}"),
        fetch_json(f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{TAG}"),
        fetch_json(f"https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{STABLE_TAG}"),
        fetch_json(f"https://api.github.com/repos/ggml-org/llama.cpp/compare/{MIN_TAG}...{TAG}?per_page=1"),
        fetch_json(f"https://api.github.com/repos/ggml-org/llama.cpp/compare/{STABLE_TAG}...{TAG}?per_page=1"),
        fetch_pointer())

if __name__ == "__main__":
    print(json.dumps(live(), sort_keys=True))
