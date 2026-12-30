"""Independent socket-pair readback, replay and framing controls."""
from concurrent.futures import ThreadPoolExecutor
import json
import socket
import unittest

from bench_chat_probe import (MODEL, NOW, OLD, VALUE, Endpoint, candidate,
                              cases, control, score)
from chat_probe import ChatProbe
from lease_resource_evidence import ResourceUser


def issue():
    probe = ChatProbe(OLD, NOW, MODEL)
    q = probe.request()
    return probe, q["prompt"].split()[-1]


def reply(value):
    return dict(status="completed", model=MODEL, text=value, role="coding",
                seconds=0.1, eval_count=22, production_dispatch=False)


def wire(body):
    return (b"HTTP/1.0 200 OK\r\nContent-Type: application/json; charset=utf-8\r\n"
            b"Content-Length: %d\r\n\r\n" % len(body) + body)


class ProbeTests(unittest.TestCase):
    def test_paired(self):
        corpus = list(cases())
        self.assertEqual(score(control, corpus),
                         dict(valid=12, accepted=0, negatives=31, false_accepts=1))
        for expected, data in corpus:
            self.assertIs(candidate(data, VALUE), expected)

    def test_replay_and_race(self):
        a, value = issue()
        b, other = issue()
        self.assertNotEqual(value, other)
        data = wire(json.dumps(reply(value)).encode())
        self.assertFalse(b.confirm(NOW, data))
        self.assertFalse(b.confirm(NOW, wire(json.dumps(reply(other)).encode())))
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(lambda _: a.confirm(NOW, data), range(32))), 1)

    def test_process_change(self):
        for before in (None, OLD, ResourceUser(True, 12)):
            with self.assertRaises(ValueError):
                ChatProbe(OLD, before, MODEL)
        for after in (OLD, ResourceUser(124, 11), ResourceUser(123, 12), None):
            p, v = issue()
            self.assertFalse(p.confirm(after, wire(json.dumps(reply(v)).encode())))

    def test_order(self):
        probe = ChatProbe(OLD, NOW, MODEL)
        self.assertFalse(probe.confirm(NOW, b""))
        with self.assertRaises(RuntimeError):
            probe.request()
        p, _ = issue()
        with self.assertRaises(RuntimeError):
            p.request()

    def test_framing(self):
        body = json.dumps(reply(VALUE)).encode()
        raw = wire(body)
        for n in range(len(raw)):
            self.assertFalse(candidate(raw[:n], VALUE))
        for data in (raw + raw, raw + b" ", raw.replace(b"Length: ", b"Length: +"),
                     raw.replace(b"Content-Type", b"X-Type"),
                     raw.replace(b"application/json", b"text/html"),
                     raw.replace(b"Content-Type", b"Transfer-Encoding: chunked\r\nContent-Type"),
                     raw.replace(b"Content-Type", b"Content-Length: 1\r\nContent-Type"),
                     wire(b'{"text":"stale",' + body[1:]), wire(b"[1]"), wire(b"\xff"),
                     wire(body.replace(b'0.1', b'NaN')), wire(body.replace(b'0.1', b'1e500')),
                     wire(body.replace(b'0.1', b'3601')), None, b"x" * 8193):
            self.assertFalse(candidate(data, VALUE))

    def test_socket_pair(self):
        class Echo(Endpoint):
            def do_POST(self):
                def produce():
                    q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    if q["role"] != "coding" or q["max_tokens"] != 64:
                        raise ValueError
                    return reply(q["prompt"].split()[-1]), 200
                self.reply_once(produce)

        for _ in range(16):
            p = ChatProbe(OLD, NOW, MODEL)
            body = json.dumps(p.request()).encode()
            server, client = socket.socketpair()
            with server, client:
                server.settimeout(2)
                client.settimeout(2)
                client.sendall(b"POST /synthetic HTTP/1.0\r\nContent-Length: %d\r\n\r\n"
                               % len(body) + body)
                h = Echo(server, ("local", 0), None)
                server.shutdown(socket.SHUT_WR)
                self.assertEqual(h.send_outcome, "flushed")
                with client.makefile("rb") as f:
                    data = f.read(8193)
                self.assertTrue(p.confirm(NOW, data))
                self.assertFalse(p.confirm(NOW, data))
