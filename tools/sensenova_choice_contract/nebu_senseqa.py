"""Experimental, local-only SenseNova capability for allowlisted synthetic QA.

There is no general image upload, file path, prompt, command or action input.
The only outputs are classifications of generated fixtures. All normal Oracle
requests fall through unchanged. No service is started by this module.
"""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import struct
import time
import zlib

try:
    from .choice_contract import validate_choice, candidate_for_simulation
except ImportError:
    from choice_contract import validate_choice, candidate_for_simulation

CASES = ("red-left", "red-middle", "red-right")
OPTIONS = ("left", "middle", "right")
PREFIX = "/senseqa"
FLAG = {"schema": 1, "enabled": True, "scope": "synthetic_qa_only"}
W, H = 384, 192
RED = (221, 28, 36)
OTHER = ((24, 106, 201), (29, 158, 73))

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result

def enabled(flag_path: Path) -> bool:
    """Fail closed on missing, invalid, oversized, symlink or extra flag fields."""
    try:
        if flag_path.is_symlink() or not flag_path.is_file() or flag_path.stat().st_size > 256:
            return False
        flag = json.loads(flag_path.read_bytes(), object_pairs_hook=_unique)
        return (type(flag) is dict and flag.keys() == FLAG.keys() and
                type(flag["schema"]) is int and flag["schema"] == 1 and
                flag["enabled"] is True and flag["scope"] == FLAG["scope"])
    except (OSError, ValueError, UnicodeError, RecursionError):
        return False

def fixture(name: str) -> bytes:
    if name not in CASES:
        raise ValueError("unapproved_fixture")
    target = CASES.index(name)
    colors = list(OTHER)
    colors.insert(target, RED)
    pixels = bytearray((236, 236, 236) * (W * H))
    for j, (left, right) in enumerate(((24, 105), (151, 232), (278, 359))):
        for y in range(52, 140):
            start = (y * W + left) * 3
            pixels[start:start + (right-left)*3] = bytes(colors[j]) * (right-left)
    return bytes(pixels)

def png(rgb: bytes) -> bytes:
    if len(rgb) != W * H * 3:
        raise ValueError("unexpected_fixture_size")
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    rows = b"".join(b"\0"+rgb[y*W*3:(y+1)*W*3] for y in range(H))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))

def deterministic(rgb: bytes) -> str:
    """Independent pixel scan, not an answer derived from fixture ID."""
    if len(rgb) != W * H * 3:
        raise ValueError("unexpected_fixture_size")
    total = sum_x = 0
    for i, (red, green, blue) in enumerate(zip(rgb[0::3], rgb[1::3], rgb[2::3])):
        if red >= 180 and green < 70 and blue < 70:
            sum_x += i % W
            total += 1
    if not total:
        raise ValueError("red_object_absent")
    return OPTIONS[min(2, (3 * sum_x) // (total * W))]

def request_bytes(rgb: bytes) -> bytes:
    img = base64.b64encode(png(rgb)).decode("ascii")
    return json.dumps({"state": "Look at the three colored rectangles in the image.",
                       "images": ["data:image/png;base64,"+img],
                       "questions": {"position": {
                         "type": "choice", "instructions": "Where is the red rectangle?",
                         "criteria": {"left": "Left", "middle": "Middle", "right": "Right"}}}},
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def parse_prompt(question):
    if type(question) is not str:
        return None
    if question == PREFIX or question.startswith(PREFIX + " "):
        name = question[len(PREFIX)+1:]
        return name if name in CASES else ""
    return None

def dispatch(question, flag_path, native, *, clock=time.perf_counter):
    """Return None for ordinary requests; limit backend to three reviewed fixtures."""
    started = clock()
    name = parse_prompt(question)
    if name is None:
        return None
    if not name:
        return {"route": "nebu-senseqa", "status": "invalid_fixture",
                "answer": "Fixture QA nao autorizada.", "complete": True,
                "generation_performed": False, "action_executed": False}
    rgb = fixture(name)
    t = clock()
    expected = deterministic(rgb)
    baseline_ms = round((clock()-t)*1000, 3)
    raw_input = request_bytes(rgb)
    data = {"fixture": name, "input_sha256": hashlib.sha256(raw_input).hexdigest(),
            "answer": expected, "expected": expected, "baseline_ms": baseline_ms,
            "complete": True, "scope": "synthetic_qa_only", "action_executed": False}
    def fallback(reason, *, attempted=False, metrics=None):
        return dict(data, route="nebu-senseqa-deterministic", model="deterministic-pixel-scan",
                    status="fallback", reason=reason, generation_performed=attempted,
                    native_selected=False, native_metrics=metrics or {},
                    total_ms=round((clock()-started)*1000, 3))
    if not enabled(Path(flag_path)):
        return fallback("feature_disabled")
    try:
        result = native(raw_input)
    except Exception:
        return fallback("native_unavailable", attempted=True)
    if type(result) is not dict:
        return fallback("backend_contract", attempted=True)
    metrics = {k: result[k] for k in ("elapsed_ms","gpu_peak_sampled_mib","gpu_samples","lease_completed","deferred_reason") if k in result}
    if result.get("status") != "completed" or result.get("lease_completed") is not True:
        reason = result.get("status")
        if reason not in ("deferred", "timeout", "runtime_failed", "integrity_failed"):
            reason = "backend_contract"
        return fallback(reason, attempted=result.get("attempted") is True, metrics=metrics)
    evidence = validate_choice(result.get("raw"), "position", OPTIONS)
    selected = candidate_for_simulation(evidence, confidence_floor=0.20, margin_floor=0.10)
    if selected is None or selected != expected:
        # Prediction may be internally consistent yet wrong.
        return fallback("abstained_or_disagreed" if evidence.valid else "invalid_native_json",
                        attempted=True, metrics=metrics)
    return dict(data, route="nebu-senseqa-sensenova", model="SenseNova-Decision-4B-Q4",
                status="completed", generation_performed=True, native_selected=True,
                confidence=evidence.confidence, margin=evidence.margin,
                native_metrics=metrics, total_ms=round((clock()-started)*1000, 3))
