"""Offline verifier for one native SenseNova-Decision choice response.

No inference, routing, tool execution, I/O or production integration.
An internally consistent prediction is not necessarily correct or calibrated.
"""
from dataclasses import dataclass
import json
import math
import re

MODEL = "SenseNova-Decision"
MAX_RESPONSE_BYTES = 16_384
MAX_OPTIONS = 32
TOLERANCE = 1e-5
IDENTIFIER = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")


@dataclass(frozen=True)
class ChoiceEvidence:
    valid: bool
    reason: str
    choice: str | None = None
    confidence: float | None = None
    margin: float | None = None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def _constant(_):
    raise ValueError("nonfinite")


def _unit(value):
    # Avoid converting an untrusted, arbitrarily large integer to float.
    return type(value) in (int, float) and 0 <= value <= 1


def _exact(value, keys):
    return type(value) is dict and value.keys() == keys


def validate_choice(raw: bytes, question_id: str, options: tuple[str, ...]) -> ChoiceEvidence:
    """Check a bounded native one-shot choice response; no ground-truth scoring.

    question_id and options are trusted, caller-created metadata. Deliberately
    exclude single-option, mixed-question, structured box and HTTP envelopes.
    """
    if (type(question_id) is not str or not IDENTIFIER.fullmatch(question_id)
            or type(options) is not tuple or not 2 <= len(options) <= MAX_OPTIONS
            or any(type(x) is not str or not IDENTIFIER.fullmatch(x) for x in options)
            or len(set(options)) != len(options)):
        raise ValueError("invalid_trusted_contract")
    def invalid(reason):
        return ChoiceEvidence(False, reason)

    if type(raw) is not bytes or not 0 < len(raw) <= MAX_RESPONSE_BYTES:
        return invalid("response_size_or_type")
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                            parse_constant=_constant)
    except (ValueError, RecursionError):
        return invalid("invalid_json")
    if not _exact(result, {"model", "answers", "usage"}) or result["model"] != MODEL:
        return invalid("envelope")
    usage = result["usage"]
    if (not _exact(usage, {"input_tokens", "output_tokens"})
            or type(usage["input_tokens"]) is not int or usage["input_tokens"] <= 0
            or type(usage["output_tokens"]) is not int or usage["output_tokens"] < 0):
        return invalid("usage")
    answers = result["answers"]
    if not _exact(answers, {question_id}):
        return invalid("questions")
    answer = answers[question_id]
    if not _exact(answer, {"type", "choice", "probabilities", "confidence"}) or answer["type"] != "choice":
        return invalid("answer_shape")
    p = answer["probabilities"]
    if (not _exact(p, set(options)) or not all(_unit(v) for v in p.values())
            or not math.isclose(math.fsum(p.values()), 1.0, rel_tol=0, abs_tol=TOLERANCE)):
        return invalid("probabilities")
    selected = answer["choice"]
    top, second = sorted(p.values(), reverse=True)[:2]
    if type(selected) is not str or selected not in p or p[selected] != top:
        return invalid("argmax")
    c = answer["confidence"]
    uniform = 1 / len(options)
    expected = max(0.0, (top - uniform) / (1 - uniform))
    if not _unit(c) or not math.isclose(c, expected, rel_tol=0, abs_tol=TOLERANCE):
        return invalid("confidence_formula")
    return ChoiceEvidence(True, "consistent", selected, float(c), float(top-second))


def candidate_for_simulation(evidence: ChoiceEvidence, *, confidence_floor: float,
                             margin_floor: float) -> str | None:
    """Return a label only, never execute an action.

    Floors must be supplied by an experiment; they are not calibrated and
    cannot authorize routing, writes or real actions.
    """
    if not _unit(confidence_floor) or not _unit(margin_floor):
        raise ValueError("invalid_experiment_floors")
    if (not evidence.valid or evidence.margin is None or evidence.confidence is None
            or evidence.margin <= 0 or evidence.margin < margin_floor
            or evidence.confidence < confidence_floor):
        return None
    return evidence.choice
