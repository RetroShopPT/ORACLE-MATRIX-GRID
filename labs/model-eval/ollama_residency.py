"""Conservative, read-only interpretation of an Ollama /api/ps snapshot.

No lease, network, loading, unloading, or configuration is performed here.
The caller supplies snapshots of the same experimental server under its lease.
Telemetry samples are not proof of GPU execution throughout a request.
"""
import re

CONTRACT = "cold_then_verified_gpu"
METRICS = ("resident_size_bytes", "resident_vram_bytes", "resident_context")


def snapshot(payload, name, revision, context):
    """Return ("cold", {}) or ("resident", metrics); reject uncertainty."""
    if (type(name) is not str or not name or type(revision) is not str
            or not re.fullmatch(r"[0-9a-f]{64}", revision)
            or type(context) is not int or context <= 0):
        raise ValueError("invalid pinned model identity")
    if type(payload) is not dict or type(payload.get("models")) is not list:
        raise ValueError("unavailable process telemetry")
    models = payload["models"]
    if not models:
        return "cold", {}
    if len(models) != 1 or type(models[0]) is not dict:
        raise ValueError("non-exclusive process residency")
    row = models[0]
    if (row.get("name") != name or row.get("model") != name
            or row.get("digest") != revision):
        raise ValueError("running model differs from pinned identity")
    metrics = dict(zip(METRICS, (row.get("size"), row.get("size_vram"),
                                row.get("context_length"))))
    validate_metrics(metrics, context)
    return "resident", metrics


def validate_metrics(row, context):
    size, vram, ctx = (row.get(key) for key in METRICS)
    if (any(type(v) is not int for v in (size, vram, ctx))
            or size <= 0 or vram != size or ctx != context):
        raise ValueError("full GPU residency or pinned context not verified")
