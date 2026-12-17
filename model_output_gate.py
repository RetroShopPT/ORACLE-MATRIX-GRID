"""Conservative formatting normalization for bounded, generated target-language expressions.

This never synthesizes the expected answer and never executes model-provided commands.
All candidates still require semantic and native compiler verification.
"""
import hashlib
import re
from target_curriculum import normalize, semantic_pass

LANG_MARKERS = {
    "ARM64": ("asm", "assembly", "arm64", "aarch64"),
    "NEON": ("c", "cpp", "c++", "neon"),
    "Metal": ("metal", "c", "cpp", "c++"),
    "VHDL": ("vhdl",),
}
MAX_RESPONSE = 2048


def canonical_candidate(language, output):
    """Return canonical text, provenance class; reject all multi-statement responses."""
    if not isinstance(output, str) or not 0 < len(output) <= MAX_RESPONSE:
        return None, "invalid_length"
    raw = output.strip()
    if "`" not in raw and "\n" not in raw and "\r" not in raw:
        try:
            return normalize(language, raw), "strict"
        except (ValueError, SyntaxError, RecursionError):
            pass
    # One single fenced snippet only, no additional prose before or after it.
    fenced = re.fullmatch(r"```([^\n`]*)\n([^\r\n`]+)\n```", raw)
    if fenced:
        label = fenced.group(1).strip().lower()
        if label not in ("", *LANG_MARKERS.get(language, ())):
            return None, "wrong_language"
        raw = fenced.group(2).strip()
    elif re.fullmatch(r"`[^`\r\n]+`", raw):
        raw = raw[1:-1].strip()
    else:
        return None, "not_one_expression"
    try:
        return normalize(language, raw), "format_recovered"
    except (ValueError, SyntaxError, RecursionError):
        return None, "invalid_grammar"


def diagnose(language, output, spec):
    canonical, kind = canonical_candidate(language, output)
    # Output hash supports deduplication without retaining model responses.
    rawhash = hashlib.sha256(output.encode("utf-8", errors="replace") if isinstance(output, str) else b"").hexdigest()
    valid = canonical is not None and semantic_pass(language, canonical, spec)
    return {
        "format": kind,
        "grammar_valid": canonical is not None,
        "semantic_valid": bool(valid),
        "raw_sha256": rawhash,
        "canonical_sha256": hashlib.sha256(canonical.encode()).hexdigest() if canonical else None,
        "canonical": canonical,
        "independent_native_validation": False,
    }


def report(outputs, holdout):
    if len(outputs) != len(holdout):
        raise ValueError("Predictions/holdout length mismatch")
    details = [diagnose(row["family"], output, row["spec"]) for output, row in zip(outputs, holdout)]
    return {
        "total": len(details),
        "grammar_count": sum(x["grammar_valid"] for x in details),
        "semantic_count": sum(x["semantic_valid"] for x in details),
        "format_recovered": sum(x["format"] == "format_recovered" for x in details),
        "reasons": {name: sum(x["format"] == name for x in details) for name in sorted({x["format"] for x in details})},
        "provenance": "model-output-format-only; no answer-based correction, no automatic promotion",
    }
