"""Read-only, fail-closed verification of a pinned local Ollama model.

Caller supplies the digest observed for the exact tag at a local engine and a
live resource/lease guard. No network, model loading, downloads or writes.
"""
import hashlib
import json
import re
from pathlib import Path

MANIFEST = "application/vnd.docker.distribution.manifest.v2+json"
MODEL = "application/vnd.ollama.image.model"
MAX_METADATA = 1024 * 1024
CHUNK = 8 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}")
COMPONENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")


def descriptor(d):
    if (type(d) is not dict or type(d.get("digest")) is not str
            or not d["digest"].startswith("sha256:")
            or not HEX.fullmatch(d["digest"][7:])
            or type(d.get("size")) is not int or d["size"] < 0
            or type(d.get("mediaType")) is not str):
        raise ValueError("invalid blob descriptor")
    return d


def checked_path(root, *parts):
    p = root.joinpath(*parts)
    if p.resolve(strict=True) != p or not p.is_file():
        raise ValueError("nonregular or redirected store path")
    return p


def read_checked(path, guard, expected=None, size=None, metadata=False):
    guard()
    before = path.stat()
    if size is not None and before.st_size != size:
        raise ValueError("descriptor size mismatch")
    if metadata and before.st_size > MAX_METADATA:
        raise ValueError("oversized manifest")
    h = hashlib.sha256()
    buf = bytearray() if metadata else None
    with path.open("rb") as f:
        while True:
            guard()
            data = f.read(CHUNK)
            if not data:
                break
            h.update(data)
            if buf is not None:
                buf.extend(data)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns, before.st_ino) != (
            after.st_size, after.st_mtime_ns, after.st_ino):
        raise ValueError("file changed while hashing")
    digest = h.hexdigest()
    if expected is not None and digest != expected:
        raise ValueError("blob SHA256 mismatch")
    return digest, bytes(buf) if buf is not None else None


def parse_manifest(raw):
    def no_duplicate_keys(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError("duplicate manifest key")
            out[k] = v
        return out
    d = json.loads(raw, object_pairs_hook=no_duplicate_keys)
    if (type(d) is not dict or type(d.get("schemaVersion")) is not int
            or d["schemaVersion"] != 2 or d.get("mediaType") != MANIFEST
            or type(d.get("layers")) is not list
            or not 1 <= len(d["layers"]) <= 64):
        raise ValueError("unsupported manifest")
    descriptor(d.get("config"))
    for layer in d["layers"]:
        descriptor(layer)
    return d


def verify(store, model, tag, expected_digest, guard):
    """Check all declared payload SHA256s; return no private paths or contents.

    Handles a direct manifest or one observed registry-manifest wrapper. The
    wrapper must contain the pinned nested manifest as its final descriptor,
    with exactly matching config and ordinary layers. No recursive wrappers.
    """
    if not callable(guard):
        raise ValueError("live guard required")
    if (not COMPONENT.fullmatch(model) or not COMPONENT.fullmatch(tag)
            or not HEX.fullmatch(expected_digest)):
        raise ValueError("explicit safe local model/tag/digest required")
    root = Path(store).resolve(strict=True)
    tag_path = checked_path(root, "manifests", "registry.ollama.ai", "library", model, tag)
    outer_sha, raw = read_checked(tag_path, guard, metadata=True)
    outer = parse_manifest(raw)
    nested = [x for x in outer["layers"] if x["mediaType"] == MANIFEST]
    wrapped = bool(nested)
    if wrapped:
        if len(nested) != 1 or nested[0] != outer["layers"][-1] or nested[0]["digest"] != "sha256:"+expected_digest:
            raise ValueError("wrapper does not pin the engine manifest")
        ref = nested[0]
        p = checked_path(root, "blobs", ref["digest"].replace(":", "-"))
        _, payload = read_checked(p, guard, expected_digest, ref["size"], metadata=True)
        inner = parse_manifest(payload)
        if outer["config"] != inner["config"] or outer["layers"][:-1] != inner["layers"]:
            raise ValueError("wrapper and pinned manifest disagree")
    else:
        if outer_sha != expected_digest:
            raise ValueError("tag digest does not match engine manifest")
        inner = outer
    descriptors = [inner["config"], *inner["layers"]]
    if (sum(d["mediaType"] == MODEL for d in inner["layers"]) != 1
            or any(d["mediaType"] == MANIFEST for d in descriptors)):
        raise ValueError("unsupported nested or ambiguous model payload")
    checked = {}
    for d in descriptors:
        dig = d["digest"][7:]
        if dig in checked:
            if checked[dig] != d["size"]:
                raise ValueError("inconsistent duplicate descriptor")
            continue
        p = checked_path(root, "blobs", "sha256-"+dig)
        read_checked(p, guard, dig, d["size"])
        checked[dig] = d["size"]
    final_outer, _ = read_checked(tag_path, guard, metadata=True)
    if final_outer != outer_sha:
        raise ValueError("tag changed while hashing")
    guard()
    return dict(model=f"{model}:{tag}", model_revision=expected_digest,
                outer_sha256=outer_sha, wrapped_manifest=wrapped,
                payload_blobs=len(checked), payload_bytes=sum(checked.values()),
                model_blob_sha256=next(d["digest"][7:] for d in inner["layers"] if d["mediaType"] == MODEL))
