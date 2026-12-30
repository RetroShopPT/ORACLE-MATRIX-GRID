import io
import json
import socket
import subprocess
import unittest
from http.client import HTTPResponse
from http.server import BaseHTTPRequestHandler

from bench_reply_once import CASES, FAULTS, TEXT, Candidate, baseline, receive, score, trial, verified_probe
from lease_resource_evidence import ResourceUser
from reply_once import SingleReplyMixin

candidate = SingleReplyMixin.reply_once


class ReplyTests(unittest.TestCase):
    def test_reference_and_candidate(self):
        self.assertEqual(score(baseline), dict(repeated=6, returned_despite_fault=14,
                                              classified_send_failure=0, controls=4))
        self.assertEqual(score(candidate), dict(repeated=0, returned_despite_fault=0,
                                               classified_send_failure=24, controls=4))

    def test_exactly_one_attempt_and_no_stale_success(self):
        for case in CASES:
            for fault in FAULTS:
                with self.subTest(case=case, fault=fault):
                    h = trial(candidate, case, fault)
                    self.assertEqual(h.runs, 1)
                    self.assertEqual(len(h.attempts), 1)
                    self.assertEqual(h.result, "send_failed")
                    self.assertTrue(h.close_connection)
                    if fault != "flush":
                        self.assertIsNone(receive(h.wfile.getvalue()))

    def test_flush_error_can_follow_receipt(self):
        h = trial(candidate, fault="flush")
        self.assertEqual(h.result, "send_failed")
        self.assertEqual(receive(h.wfile.getvalue()), (200, {"status": "completed", "text": TEXT}))

    def test_utf8_and_every_truncation(self):
        h = trial(candidate)
        self.assertEqual(h.result, "flushed")
        data = h.wfile.getvalue()
        self.assertEqual(receive(data), (200, {"status": "completed", "text": TEXT}))
        for i in range(len(data)):
            self.assertIsNone(receive(data[:i]), i)
        for extra in [b"\x00", data]:
            self.assertIsNone(receive(data+extra))
        for header in [b"Transfer-Encoding: chunked", b"Content-Length: 1"]:
            self.assertIsNone(receive(data.replace(b"\r\n\r\n", b"\r\n"+header+b"\r\n\r\n")))

    def test_reused_pid_and_exact_client_readback(self):
        old = ResourceUser(123, 11)
        new = ResourceUser(123, 20)
        later = ResourceUser(123, 21)
        data = trial(candidate).wfile.getvalue()
        self.assertTrue(verified_probe(old, new, new, data, TEXT))
        for a,b in [(old, old), (new, later), (None, new), (new, None),
                    (new, ResourceUser(456, 20)), (ResourceUser(True, 20), new)]:
            self.assertFalse(verified_probe(old, a, b, data, TEXT))
        for raw, expected in [(data, "another probe"), (data[:-1], TEXT),
                              (trial(candidate, "deferred").wfile.getvalue(), TEXT)]:
            self.assertFalse(verified_probe(old, new, new, raw, expected))

    def test_encoding_before_headers(self):
        for value in (float("nan"), object(), "\ud800"):
            h = Candidate.__new__(Candidate)
            h.send_outcome = "unobserved"
            h.wfile, h.attempts = io.BytesIO(), []
            h.request_version = "HTTP/1.0"
            h.requestline = "POST / HTTP/1.0"
            h.command = "POST"
            h.reply_once(lambda: ({"bad": value}, 200))
            self.assertEqual(h.attempts, [500])
            self.assertEqual(receive(h.wfile.getvalue()), (500, {"error": "encoding"}))
            with self.assertRaises(RuntimeError):
                h.reply_once(lambda: self.fail("double dispatch"))

    def test_invalid_write_counts_and_closed_stream(self):
        class Writer(io.BytesIO):
            def write(self, data):
                if outcome == "closed":
                    raise ValueError
                return outcome
        for outcome in [None, -1, True, 0, 100000, "closed"]:
            w = Writer()
            h = Candidate.__new__(Candidate)
            h.rfile = io.BytesIO(b'POST / HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}')
            h.wfile, h.runs, h.attempts, h.strategy = w, 0, [], candidate
            h.handle_one_request()
            self.assertIs(h.wfile, w)
            self.assertTrue(h.close_connection)
            self.assertEqual(h.send_outcome, "send_failed")
            self.assertEqual(h.attempts, [400])

    def test_socket_pair_independent_client(self):
        # No listener. Native unbuffered writer and standard library client.
        class Endpoint(SingleReplyMixin, BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                def produce():
                    if self.path == "/timeout":
                        raise subprocess.TimeoutExpired("synthetic", 1)
                    return {"text": TEXT, "status": "completed"}, 200
                self.reply_once(produce)

        for path, code in [("/", 200), ("/timeout", 503)]:
            with self.subTest(path=path):
                server, client = socket.socketpair()
                with server, client:
                    server.settimeout(2)
                    client.settimeout(2)
                    client.sendall(f"POST {path} HTTP/1.0\r\nContent-Length: 0\r\n\r\n".encode())
                    h = Endpoint(server, ("local", 0), None)
                    self.assertEqual(h.send_outcome, "flushed")
                    with HTTPResponse(client) as r:
                        r.begin()
                        self.assertEqual(r.status, code)
                        obj = json.loads(r.read())
                        self.assertEqual(obj.get("text"), TEXT if code == 200 else None)

    def test_bad_or_ambiguous_envelope(self):
        for body in [b'{"text":"old","text":"new","status":"completed"}',
                     b'{"text":"\xff"}', b'['*1100+b']'*1100]:
            data = b"HTTP/1.0 200 OK\r\nContent-Length: %d\r\n\r\n" % len(body) + body
            self.assertIsNone(receive(data))

    def test_no_second_attempt_when_client_disconnects(self):
        class Endpoint(SingleReplyMixin, BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.calls = 0

                def produce():
                    self.calls += 1
                    return {"text": TEXT}, 200

                self.reply_once(produce)

        # Peer exits after sending its complete request. Unix socketpair is
        # synchronous here, TCP implementations may buffer before seeing EOF.
        if not hasattr(socket, "AF_UNIX") or not hasattr(socket, "MSG_NOSIGNAL"):
            self.skipTest("requires Unix socketpair")
        server, client = socket.socketpair(socket.AF_UNIX)
        with server, client:
            server.settimeout(2)
            client.sendall(b"POST / HTTP/1.0\r\nContent-Length: 0\r\n\r\n")
            client.close()
            h = Endpoint(server, ("local", 0), None)
            self.assertEqual(h.calls, 1)
            self.assertEqual(h.send_outcome, "send_failed")
