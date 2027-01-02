"""Experimental single-response boundary for synchronous JSON requests."""
import json
import subprocess


class _WriteFailure(OSError):
    pass


class _CheckedWriter:
    """Blocking binary writer. Abort on ambiguous counts, without retrying."""
    def __init__(self, stream):
        self.stream = stream

    def write(self, data):
        try:
            n = self.stream.write(data)
        except (OSError, ValueError) as exc:
            raise _WriteFailure from exc
        if type(n) is not int or n != len(data):
            raise _WriteFailure
        return n

    def flush(self):
        try:
            self.stream.flush()
        except (OSError, ValueError) as exc:
            raise _WriteFailure from exc


class SingleReplyMixin:
    """Use before BaseHTTPRequestHandler with blocking, unbuffered wfile.

    A successful flush is a local observation only. The client must still
    validate the response. No retry, process operation or lease decision.
    """
    def handle_one_request(self):
        original = self.wfile
        self.send_outcome = "unobserved"
        self.wfile = _CheckedWriter(original)
        try:
            super().handle_one_request()
            if self.send_outcome == "written":
                self.send_outcome = "flushed"
        except _WriteFailure:
            self.close_connection = True
            self.send_outcome = "send_failed"
        finally:
            self.wfile = original

    def reply_once(self, produce):
        """Call once from the method handler. Only produce may report a backend error."""
        if self.send_outcome != "unobserved":
            self.close_connection = True
            raise RuntimeError("response already started")
        self.send_outcome = "preparing"
        try:
            payload, code = produce()
        except (ValueError, KeyError, TypeError):
            payload, code = {"error": "invalid"}, 400
        except (OSError, subprocess.TimeoutExpired):
            payload, code = {"error": "unavailable"}, 503
        try:
            if type(code) is not int or code not in (200, 400, 404, 503):
                raise ValueError
            raw = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (ValueError, TypeError, RecursionError, OverflowError):
            raw, code = b'{"error":"encoding"}', 500

        self.send_outcome = "sending"
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
        self.send_outcome = "written"
