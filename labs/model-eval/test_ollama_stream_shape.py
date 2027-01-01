"""Public synthetic NDJSON controls; no real inference or private holdout."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_probe_transport import FaultyOllama, SEED, BASE, IDENTITY
from test_resumable_probe import Response
from test_gpu_residency import COLD

FULL = {"models": [{"name": "test", "model": "test",
                   "digest": IDENTITY["model_revision"], "size": 5000,
                   "size_vram": 5000, "context_length": 1024}]}
STOP = b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":1000000}'

def frame(answer):
    return json.dumps({"message":{"content":answer}}).encode()

# Each alteration precedes a valid exact visible answer and terminal frame,
# unless it replaces the actual terminal frame. No private prompts or seeds.
BAD = [
    ("content-zero", b'{"message":{"content":0}}', None),
    ("content-false", b'{"message":{"content":false}}', None),
    ("content-list", b'{"message":{"content":[]}}', None),
    ("content-object", b'{"message":{"content":{}}}', None),
    ("content-null", b'{"message":{"content":null}}', None),
    ("message-null", b'{"message":null}', None),
    ("message-list", b'{"message":[]}', None),
    ("top-null", b'null', None),
    ("top-list", b'[]', None),
    ("top-string", b'"untrusted fixture marker"', None),
    ("done-string", b'{"done":"false"}', None),
    ("done-number", b'{"done":0}', None),
    ("reason-before-done", b'{"done":false,"done_reason":"stop"}', None),
    ("duplicate-content", b'{"message":{"content":"untrusted marker","content":""}}', None),
    ("duplicate-message", b'{"message":{"content":"untrusted marker"},"message":{}}', None),
    ("duplicate-done", None, b'{"done":false,"done":true,"done_reason":"stop"}'),
    ("duplicate-reason", None, b'{"done":true,"done_reason":"length","done_reason":"stop"}'),
    ("non-json-nan", b'{"extra":NaN}', None),
    ("non-json-infinity", b'{"extra":Infinity}', None),
    ("reason-number", None, b'{"done":true,"done_reason":0}'),
    ("count-fraction", None, b'{"done":true,"done_reason":"stop","eval_count":1.5}'),
    ("duration-boolean", None, b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":true}'),
    ("duration-negative", None, b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":-1}'),
    ("duration-text", None, b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":"1"}'),
    ("thinking-wrong-type", b'{"message":{"thinking":false,"content":""}}', None),
]

def observe(prefix, terminal):
    def faulty(answer):
        return Response(([prefix] if prefix is not None else []) +
                        [frame(answer), terminal or STOP])
    mock = FaultyOllama(faulty)
    with tempfile.TemporaryDirectory() as d:
        with ProbeCheckpoint(Path(d)/"probe.db", IDENTITY) as cp:
            snapshots = iter([COLD]+[FULL]*47)
            with contextlib.redirect_stdout(io.StringIO()), patch.object(
                    probe.urllib.request, "build_opener", return_value=mock):
                try:
                    result = probe.run(BASE,"test","ollama",SEED,lambda:None,
                        checkpoint=cp,keep_alive_s=30,observe_processes=lambda:next(snapshots))
                    status = "admitted"
                except probe.ProbeInterrupted as exc:
                    status = "redacted_interrupt" if (
                        exc.phase=="reading_stream" and exc.reason=="ValueError"
                        and "untrusted" not in str(exc)) else "other_interrupt"
                except Exception as exc:
                    status = type(exc).__name__
                return status, len(mock.calls), cp.db.execute("select count(*) from cases").fetchone()[0]

class StreamShapeTests(unittest.TestCase):
    def test_bad_ndjson_does_not_checkpoint_or_dispatch_again(self):
        for name, prefix, terminal in BAD:
            with self.subTest(name=name):
                self.assertEqual(observe(prefix,terminal),("redacted_interrupt",4,3))

    def test_good_controls_keep_semantics(self):
        for prefix,term in [
            (b'{"done":false,"message":{"content":"","thinking":"not an answer"}}',STOP),
            (b'{"done":false,"message":{"content":""},"done_reason":""}',STOP),
            (b'{"message":{},"unknown_extension":123}',b'{"done":true,"done_reason":"stop"}'),
            (b'{"done":false,"message":{"content":""}}',b'{"done":true,"done_reason":"length","eval_count":0,"eval_duration":0}'),
        ]:
            with self.subTest(prefix=prefix):
                self.assertEqual(observe(prefix,term),("admitted",24,24))

    def test_real_loopback_malformed_frame(self):
        # Same HTTP route as the wire smoke test, model replaced with a
        # temporary fixture. Protocol 4's process witness is synthetic.
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        calls=[]
        by_prompt={row["prompt"]:row["expected"] for row in probe.cases(SEED)}
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_POST(self):
                data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                prompt=data["messages"][0]["content"]
                calls.append(prompt)
                parts=[frame(by_prompt[prompt]),STOP]
                if len(calls)==4:
                    parts.insert(0,b'{"message":{"content":false}}')
                body=b"\n".join(parts)+b"\n"
                self.send_response(200)
                self.send_header("Content-Type","application/x-ndjson")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        server=HTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.05})
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as d, ProbeCheckpoint(Path(d)/"p.db",IDENTITY) as cp:
                snapshots=iter([COLD]+[FULL]*47)
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(probe.ProbeInterrupted) as caught:
                    probe.run(f"http://127.0.0.1:{server.server_port}","test","ollama",SEED,
                         lambda:None,checkpoint=cp,keep_alive_s=30,observe_processes=lambda:next(snapshots))
                self.assertEqual(caught.exception.phase,"reading_stream")
                self.assertEqual(caught.exception.reason,"ValueError")
                self.assertEqual(len(calls),4)
                self.assertEqual(cp.db.execute("select count(*) from cases").fetchone()[0],3)
        finally:
            server.shutdown()
            thread.join(timeout=3)
            server.server_close()

if __name__=="__main__":
    unittest.main()
