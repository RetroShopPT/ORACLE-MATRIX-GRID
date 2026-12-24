"""Pure qualification of the pinned upstream official image response.

This checker does not run inference or execute actions. The expected bounds are
from the official English image smoke fixture at the documented source pin.
"""
import math

REFERENCE_BOX = (0.074, 0.158, 0.345, 0.635)
IOU_THRESHOLD = 0.6


def _probability(value):
    return type(value) in (float, int) and math.isfinite(value) and 0 <= value <= 1


def evaluate(answer):
    try:
        answers = answer["answers"]
        c, b = answers["position"], answers["parcel"]
        p = c["probabilities"]
        box = b["bbox"]
        x1, y1, x2, y2 = (box[k] for k in ("x1", "y1", "x2", "y2"))
        if not all(_probability(v) for v in (x1, y1, x2, y2)):
            return {"schema_valid": False, "passed": False}
        ref = REFERENCE_BOX
        inter = max(0, min(x2, ref[2]) - max(x1, ref[0])) * max(0, min(y2, ref[3]) - max(y1, ref[1]))
        union = (x2-x1)*(y2-y1) + (ref[2]-ref[0])*(ref[3]-ref[1]) - inter
        iou = inter / union if union > 0 else 0
        tokens = answer["usage"]["input_tokens"]
        valid = (
            set(answers) == {"position", "parcel"} and
            type(tokens) is int and tokens > 0 and
            c["type"] == "choice" and set(p) == {"left", "middle", "right"} and
            all(_probability(v) for v in p.values()) and
            math.isclose(sum(p.values()), 1, abs_tol=1e-5) and
            c["choice"] in p and p[c["choice"]] == max(p.values()) and
            all(_probability(z["confidence"]) for z in (c, b)) and
            b["type"] == "bbox" and b["coordinate_format"] == "normalized_xyxy" and
            0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1
        )
        return {"schema_valid": valid, "choice": c["choice"], "expected": "left", "iou": iou,
                "iou_threshold": IOU_THRESHOLD, "passed": valid and c["choice"] == "left" and iou >= IOU_THRESHOLD,
                "input_tokens": tokens}
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return {"schema_valid": False, "passed": False}
