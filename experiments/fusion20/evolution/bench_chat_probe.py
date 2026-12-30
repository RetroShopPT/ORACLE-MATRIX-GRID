"""Paired, in-memory HTTP observations. No requests leave this process."""
import io
import json
from http.server import BaseHTTPRequestHandler
from statistics import median
from time import perf_counter_ns

from bench_reply_once import verified_probe
from chat_probe import _confirm
from lease_resource_evidence import ResourceUser
from reply_once import SingleReplyMixin

OLD = ResourceUser(123, 10)
NOW = ResourceUser(123, 11)
ROLE, MODEL = "coding", "synthetic-small"
VALUE = "0123456789abcdef0123456789abcdef"


class Endpoint(SingleReplyMixin, BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass


def render(payload, code=200):
    handler = Endpoint.__new__(Endpoint)
    handler.request_version = "HTTP/1.0"
    handler.command = "POST"
    handler.requestline = "POST /synthetic HTTP/1.0"
    handler.wfile = io.BytesIO()
    handler.send_outcome = "unobserved"
    handler.reply_once(lambda: (payload, code))
    return handler.wfile.getvalue()


def cases(value=VALUE):
    row = dict(text=value, status="completed", role=ROLE, model=MODEL,
               seconds=0.25, eval_count=23, production_dispatch=False)
    for count in (1, 23, 64):
        for elapsed in (0, 0.01, 1, 2.5):
            yield True, render(dict(row, eval_count=count, seconds=elapsed))
    yield False, render(dict(status="completed", text=value))
    yield False, render(row, 503)
    for field, variants in {
        "text": ("stale", value + " ", "", None),
        "status": ("failed", "deferred"),
        "role": ("analysis", None),
        "model": ("another", None),
        "seconds": (True, -1, "1"),
        "eval_count": (0, -1, True, None, 65),
        "production_dispatch": (True, 0, None),
        "error": ("failure",),
    }.items():
        for variant in variants:
            yield False, render(dict(row, **{field: variant}))
    for key in row:
        yield False, render({k: v for k, v in row.items() if k != key})


def control(raw, expected):
    return verified_probe(OLD, NOW, NOW, raw, expected)


def score(fn, corpus):
    n = fp = ok = 0
    for positive, raw in corpus:
        decision = fn(raw, VALUE)
        n += positive
        ok += positive and decision
        fp += not positive and decision
    return dict(valid=n, accepted=ok, negatives=len(corpus)-n, false_accepts=fp)


def compare(candidate):
    corpus = list(cases())
    methods = (control, candidate)
    samples = [[], []]
    for i in range(110):
        for j in (i % 2, 1 - i % 2):
            t = perf_counter_ns()
            score(methods[j], corpus)
            elapsed = perf_counter_ns() - t
            if i >= 10:
                samples[j].append(elapsed)
    def summary(j):
        values = sorted(samples[j])
        return dict(**score(methods[j], corpus), p50_ns=round(median(values)),
                    p95_ns=values[94], p99_ns=values[98])
    return dict(before=summary(0), after=summary(1))


def candidate(raw, expected):
    # Fixed challenge for paired scoring only. Freshness is tested separately.
    return _confirm(OLD, NOW, NOW, raw, expected, MODEL)


if __name__ == "__main__":
    print(json.dumps(compare(candidate)))
