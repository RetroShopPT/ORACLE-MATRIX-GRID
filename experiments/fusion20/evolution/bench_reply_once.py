"""One synthetic POST through the standard HTTP parser, no sockets or model."""
import io
import json
from http.client import HTTPException, HTTPResponse
from http.server import BaseHTTPRequestHandler
from statistics import median
from time import perf_counter_ns

from lease_resource_evidence import _valid_user
from reply_once import SingleReplyMixin

TEXT = "Ação concluída ✓"
CASES = ("ok", "deferred", "invalid", "timeout")
FAULTS = ("headers", "body", "partial", "short_header", "short_body", "flush")


class Stream(io.BytesIO):
    """Inject one fault. Subsequent writes succeed to expose accidental retries."""
    def __init__(self, fault):
        super().__init__()
        self.fault = fault
        self.calls = 0

    def write(self, data):
        self.calls += 1
        phase = {1: "headers", 2: "body"}.get(self.calls)
        if phase and self.fault == phase:
            raise BrokenPipeError
        if phase == "body" and self.fault == "partial":
            super().write(data[:7])
            raise ConnectionResetError
        if (phase, self.fault) in (("headers", "short_header"), ("body", "short_body")):
            return super().write(data[:-1])
        return super().write(data)

    def flush(self):
        if self.fault == "flush":
            self.fault = None
            raise OSError
        super().flush()


def baseline(handler, produce):
    # Model the previous exception boundary, without application details.
    def emit(obj, status):
        raw = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(raw)))
        handler.end_headers()
        handler.wfile.write(raw)
    try:
        emit(*produce())
    except (ValueError, KeyError, TypeError):
        emit({"error": "invalid"}, 400)
    except OSError:
        emit({"error": "unavailable"}, 503)
    return "returned"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_response(self, code, message=None):
        self.attempts.append(code)
        super().send_response(code, message)

    def do_POST(self):
        def produce():
            self.runs += 1
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if q["case"] == "timeout":
                raise TimeoutError
            if q["case"] == "invalid":
                raise ValueError
            if q["case"] == "deferred":
                return {"status": "deferred"}, 503
            return {"status": "completed", "text": TEXT}, 200

        self.result = self.strategy(self, produce)


class Candidate(SingleReplyMixin, Handler):
    pass


def trial(strategy, case="ok", fault=None):
    cls = Candidate if strategy is SingleReplyMixin.reply_once else Handler
    handler = cls.__new__(cls)
    handler.strategy = strategy
    handler.result = None
    handler.runs = 0
    handler.attempts = []
    data = json.dumps({"case": case}).encode()
    handler.rfile = io.BytesIO(b"POST /synthetic HTTP/1.0\r\nContent-Length: %d\r\n\r\n" % len(data) + data)
    handler.wfile = Stream(fault)
    handler.close_connection = True
    try:
        handler.handle_one_request()
    except OSError:
        handler.result = "propagated"
    if cls is Candidate:
        handler.result = handler.send_outcome
    return handler


class Input(io.BytesIO):
    def close(self):
        # Keep the transcript readable after HTTPResponse closes its stream.
        pass


class Receiver:
    def __init__(self, data):
        self.buf = Input(data)

    def makefile(self, mode):
        return self.buf


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("ambiguous response")
    return result


def receive(data):
    if type(data) is not bytes or len(data) > 8192:
        return None
    peer = Receiver(data)
    try:
        response = HTTPResponse(peer)
        response.begin()
        if (response.length is None or response.length > 4096
                or len(response.headers.get_all("Content-Length", [])) != 1
                or "Transfer-Encoding" in response.headers):
            return None
        raw = response.read()
        if peer.buf.read(1):
            return None
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        return (response.status, obj) if type(obj) is dict else None
    except (HTTPException, ValueError, OSError, RecursionError):
        return None


def verified_probe(previous, before, after, transcript, expected):
    """Lab only. Caller supplies verified process samples and a fresh challenge.

    Compare a known response for this synthetic transaction. The PID alone
    cannot bind the same listener instance across both observations.
    """
    if not all(_valid_user(u) for u in (previous, before, after)):
        return False
    if before != after or before.start_filetime <= previous.start_filetime:
        return False
    if type(expected) is not str or not expected.strip():
        return False
    return receive(transcript) == (200, {"status": "completed", "text": expected})


def score(strategy):
    repeated = silent = rejected = controls = 0
    for case in CASES:
        for fault in (None, *FAULTS):
            h = trial(strategy, case, fault)
            assert h.runs == 1
            repeated += len(h.attempts) > 1
            reply = receive(h.wfile.getvalue())
            if not fault:
                controls += bool(reply and reply[0] == dict(ok=200, deferred=503, invalid=400, timeout=503)[case])
            else:
                silent += h.result in ("returned", "flushed")
                rejected += h.result == "send_failed"
    return dict(repeated=repeated, returned_despite_fault=silent,
                classified_send_failure=rejected, controls=controls)


def measure(candidate):
    results = [[], []]
    for i in range(110):
        for j in (i % 2, 1 - i % 2):
            fn = (baseline, candidate)[j]
            start = perf_counter_ns()
            for _ in range(30):
                trial(fn)
            ns = (perf_counter_ns() - start) / 30
            if i >= 10:
                results[j].append(ns)
    return [dict(p50_ns=round(median(t)), p95_ns=round(sorted(t)[94]),
                 p99_ns=round(sorted(t)[98])) for t in results]


if __name__ == "__main__":
    candidate = SingleReplyMixin.reply_once
    print(json.dumps(dict(baseline=score(baseline), candidate=score(candidate),
                          cost=measure(candidate))))
