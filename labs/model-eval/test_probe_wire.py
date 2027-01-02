"""Loopback HTTP witness for the experimental probe; no real model or private cases."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import model_probe as probe
from probe_checkpoint import ProbeCheckpoint

SEED = 108
IDENTITY = dict(node="loopback-fixture", engine_revision="fixture-v1",
                model_revision="b"*64, device="fixture", execution_config="fixed")


@contextlib.contextmanager
def wire_fixture(mode):
    rows = probe.cases(SEED)
    by_prompt = {row["prompt"]: row["expected"] for row in rows}
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            prompt = request["messages"][0]["content"]
            calls.append(prompt)
            content = json.dumps({"message": {"content": by_prompt[prompt]}}).encode() + b"\n"
            terminal = b'{"done":true,"done_reason":"stop","eval_count":1,"eval_duration":1000000}\n'
            if len(calls) == 4:
                if mode == "broken-chunk":
                    # Declare a chunk larger than the bytes sent, then close.
                    self.send_response(200)
                    self.send_header("Transfer-Encoding", "chunked")
                    self.end_headers()
                    self.wfile.write(b"100\r\n" + content)
                    self.wfile.flush()
                    self.close_connection = True
                    return
                if mode == "503":
                    self.send_error(503, "fixture-only diagnostic")
                    return
                if mode == "missing-terminal":
                    terminal = b""
            body = content + terminal
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05})
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", calls
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


class ProbeWireTest(unittest.TestCase):
    def assert_interrupted(self, mode, reason):
        with wire_fixture(mode) as (base, calls), tempfile.TemporaryDirectory() as d:
            path = Path(d) / "checkpoint.sqlite3"
            with ProbeCheckpoint(path, IDENTITY) as cp, contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(probe.ProbeInterrupted) as caught:
                    probe.run(base, "fixture", "ollama", SEED, lambda: None, checkpoint=cp)
                self.assertEqual(caught.exception.reason, reason)
                self.assertEqual(caught.exception.case_id, probe.cases(SEED)[3]["id"])
                self.assertNotIn("fixture-only diagnostic", str(caught.exception))
                self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3)
                self.assertEqual(len(calls), 4)

    def test_broken_http_chunk(self):
        self.assert_interrupted("broken-chunk", "IncompleteRead")

    def test_http_503(self):
        self.assert_interrupted("503", "HTTPError")

    def test_missing_terminal_on_wire(self):
        self.assert_interrupted("missing-terminal", "MissingTerminal")


if __name__ == "__main__":
    unittest.main()
