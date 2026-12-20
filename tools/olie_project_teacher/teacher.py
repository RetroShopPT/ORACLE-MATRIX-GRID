"""Bounded local Fusion teacher adapter. No network or execution on its own."""
from typing import Callable

MODEL = "ORACLE FUSION AUTO"
MAX_PROMPT = 7000
MIN_TOKENS = 128
MAX_TOKENS = 768


def ask_local(http: Callable, endpoint: str, prompt: str, max_tokens: int = 512):
    """Use the existing authenticated loopback Fusion transport and its guards."""
    if endpoint not in ("http://127.0.0.1:8767", "http://127.0.0.1:8084"):
        raise ValueError("Unsupported Fusion endpoint")
    if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= MAX_PROMPT:
        raise ValueError("Invalid prompt")
    if len(prompt) > MAX_PROMPT or type(max_tokens) is not int or not MIN_TOKENS <= max_tokens <= MAX_TOKENS:
        raise ValueError("Invalid budget")
    result = http(endpoint + "/v1/chat/completions", {
        "model": MODEL, "messages": [{"role": "user", "content": prompt}],
        "stream": False, "max_tokens": max_tokens,
    }, timeout=340)
    return assess(result, max_tokens)


def assess(result, budget):
    """Never infer completeness from transport success; no automatic retry."""
    try:
        choice = result["choices"][0]
        answer = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"status": "invalid_response", "complete": False, "answer": ""}
    if not isinstance(answer, str) or not answer.strip():
        return {"status": "invalid_response", "complete": False, "answer": ""}
    reason = choice.get("finish_reason")
    if reason == "length":
        status = "incomplete_token_limit"
    elif reason == "stop" and not choice["message"].get("tool_calls"):
        status = "generation_stopped"
    elif reason in ("content_filter", "tool_calls", "function_call"):
        status = "not_final_answer"
    else:
        status = "completion_unverified"
    return {"status": status, "complete": status == "generation_stopped",
            "answer": answer, "finish_reason": reason, "requested_tokens": budget,
            "model": result.get("model"), "semantic_quality_verified": False,
            "automatic_retry": False}


def review_sections(answer, required):
    """Check structure only; exact required keys and distinct, nonempty sections."""
    import json
    if not isinstance(answer,str) or not 1 <= len(answer) <= 12000:
        return {"status":"review_required","reason":"invalid_size"}
    try:
        sections=json.loads(answer)
    except (ValueError,TypeError):
        return {"status":"review_required","reason":"not_valid_json"}
    if not isinstance(sections,dict) or set(sections)!=set(required):
        return {"status":"review_required","reason":"missing_or_extra_sections"}
    values=list(sections.values())
    if not all(isinstance(v,str) and 1 <= len(v.strip()) <= 1200 for v in values):
        return {"status":"review_required","reason":"empty_or_oversized_sections"}
    if len({" ".join(v.casefold().split()) for v in values})!=len(values):
        return {"status":"review_required","reason":"duplicated_sections"}
    return {"status":"structure_pass","semantic_quality_verified":False,"sections":sections}
