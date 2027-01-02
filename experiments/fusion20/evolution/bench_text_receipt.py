"""Reproduce the observed synchronous text status rule with synthetic JSON."""
import asyncio
import json
from statistics import median
from time import perf_counter_ns


def examples():
    msg = dict(role="assistant", content="synthetic text")
    valid = dict(done=True, done_reason="stop", message=msg)
    return {
        "normal": (valid, "text_stop"),
        "unicode": (dict(valid, message=dict(msg, content="  ação  ")), "text_stop"),
        "no_flag": (dict(message=msg, done_reason="stop"), "unknown_done"),
        "number": (dict(valid, done=1), "unknown_done"),
        "string": (dict(valid, done="true"), "unknown_done"),
        "partial": (dict(valid, done=False), "unfinished"),
        "error": (dict(valid, error="synthetic detail"), "error"),
        "limit": (dict(valid, done_reason="length"), "length"),
        "unknown": (dict(valid, done_reason="other"), "unknown_reason"),
        "no_reason": (dict(message=msg, done=True), "unknown_reason"),
        "no_message": (dict(done=True, done_reason="stop"), "invalid_message"),
        "wrong_role": (dict(valid, message=dict(msg, role="user")), "invalid_message"),
        "blank": (dict(valid, message=dict(msg, content=" \t\n")), "empty"),
        "no_content": (dict(valid, message=dict(role="assistant")), "empty"),
        "null": (dict(valid, message=dict(msg, content=None)), "invalid_content"),
        "tool": (dict(valid, message=dict(msg, tool_calls=[{}])), "tool_call"),
    }


def trial(payload, receipt_type=None, fault=None):
    """Same owner sequence in each arm. No real marker, locks or model."""
    trace = []
    retained = False
    receipt = receipt_type() if receipt_type else None
    status = "failed"
    try:
        retained = True
        trace.append("execute")
        if fault == "timeout":
            raise TimeoutError
        if receipt:
            receipt.answered(payload)
        if fault == "cancel":
            raise asyncio.CancelledError
        for idle in (False, fault != "busy"):
            trace.append("idle")
            if receipt:
                receipt.checked(idle)
            if idle:
                break
        if not idle:
            raise TimeoutError
        trace.append("release")
        if fault == "release":
            raise OSError
        retained = False
        if receipt:
            receipt.released()
        if fault == "unwind":
            raise OSError
        trace.append("return")
        # Simplified text response path after the synchronous guard returns.
        payload.get("message", {}).get("content", "")
        status = "completed"
    except (TimeoutError, OSError, asyncio.CancelledError) as exc:
        status = type(exc).__name__
    record = receipt.finish(status == "completed") if receipt else None
    return trace, retained, status, record


def score(receipt_type=None):
    true = false = missed = correct_rejections = 0
    for payload, expected in examples().values():
        _, _, status, record = trial(payload, receipt_type)
        observed = record["confirmed_text"] if record else status == "completed"
        ok = expected == "text_stop"
        true += observed and ok
        false += observed and not ok
        missed += not observed and ok
        correct_rejections += not observed and not ok
    return dict(valid=true, false_confirmations=false, missed=missed,
                correct_rejections=correct_rejections)


def benchmark(receipt_type):
    payload = examples()["normal"][0]
    samples = [[], []]
    for i in range(110):
        for j in (i % 2, 1 - i % 2):
            cls = (None, receipt_type)[j]
            start = perf_counter_ns()
            for _ in range(500):
                trial(payload, cls)
            elapsed = (perf_counter_ns() - start) / 500
            if i >= 10:
                samples[j].append(elapsed)
    return [dict(p50_ns=round(median(t)), p95_ns=round(sorted(t)[94]),
                 p99_ns=round(sorted(t)[98])) for t in samples]


if __name__ == "__main__":
    from text_receipt import TextReceipt
    print(json.dumps(dict(baseline=score(), candidate=score(TextReceipt),
                          cost=benchmark(TextReceipt))))
