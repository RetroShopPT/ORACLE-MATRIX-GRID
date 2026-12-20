"""Promptfoo local provider. Route fixtures never run inference."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from oracle_routing_v1.routing import select
from oracle_routing_v1.teacher import assess, review_sections


def call_api(prompt, options, context):
    case = json.loads(prompt)
    if "baseline" in case:
        value = select(case["question"], case["baseline"])
    elif "finish" in case:
        choice = {"message": {"content": "exemplo"}, "finish_reason": case["finish"]}
        value = assess({"choices": [choice]}, 512)["status"]
    else:
        value = review_sections(json.dumps(case["sections"]), ["code", "tests"])["status"]
    return {"output": value}
