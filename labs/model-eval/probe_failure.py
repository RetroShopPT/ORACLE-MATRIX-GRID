"""Redacted, structured evidence for an interrupted exact-answer probe.

This is a reporting helper only. It never retries, scores, releases a lease,
unloads models, or decides that a backend has recovered.
"""
import math
from model_probe import ProbeInterrupted

# Only known class names emitted by model_probe, never arbitrary exception text.
REASONS = frozenset({
    "TimeoutError", "URLError", "HTTPError", "IncompleteRead",
    "RemoteDisconnected", "ConnectionResetError", "ConnectionAbortedError",
    "ConnectionRefusedError", "ConnectionError", "BrokenPipeError",
    "OSError", "PermissionError", "SSLError", "HTTPException",
    "JSONDecodeError", "UnicodeDecodeError", "ValueError", "RuntimeError",
    "MissingTerminal",
})


PHASES = frozenset({"opening_response", "reading_stream", "finalizing_response", "missing_terminal"})


def transport_failure_record(exc):
    """Preserve the reason and duration while withholding case ID and content."""
    if type(exc) is not ProbeInterrupted:
        raise TypeError("expected ProbeInterrupted")
    reason = exc.reason
    elapsed = exc.elapsed_ms
    safe_reason = reason if type(reason) is str and reason in REASONS else "UnknownTransportError"
    # Bound conversion to avoid overflow with malformed inputs. Milliseconds
    # beyond 24h are treated as unavailable instead of creating false precision.
    duration = (round(float(elapsed), 3) if type(elapsed) in (float, int)
                and 0 <= elapsed <= 86400000 and math.isfinite(elapsed) else None)
    phase = exc.phase
    safe_phase = phase if type(phase) is str and phase in PHASES else None
    return {
        "status": "uncertain_backend",
        "error_class": "ProbeInterrupted",
        "transport_reason": safe_reason,
        "transport_phase": safe_phase,
        "elapsed_ms": duration,
        "result_admitted": False,
        "recovery_required": True,
    }
