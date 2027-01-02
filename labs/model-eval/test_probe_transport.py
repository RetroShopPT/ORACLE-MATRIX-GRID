"""Synthetic transport failures: no private evaluation rows, no real model."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_resumable_probe import MockOllama, Response

SEED = 107
BASE = "http://127.0.0.1:12345"
IDENTITY = dict(node="mock", engine_revision="mock-v1",
                model_revision="a"*64, device="mock", execution_config="fixed")

class FaultyOllama(MockOllama):
    def __init__(self, fault, fail_at=4):
        super().__init__(probe.cases(SEED))
        self.fault = fault
        self.fail_at = fail_at
    def open(self, request, timeout):
        data = json.loads(request.data)
        prompt = data["messages"][0]["content"]
        if len(self.calls) + 1 == self.fail_at:
            self.calls.append(prompt)
            return self.fault(self.by_prompt[prompt])
        return super().open(request, timeout)

def timeout(_):
    raise TimeoutError("simulated private diagnostic")

class ProbeTransportTest(unittest.TestCase):
    def run_mock(self, mock, *, checkpoint=None, backend="ollama"):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(
            probe.urllib.request, "build_opener", return_value=mock):
            return probe.run(BASE, "test", backend, SEED, lambda: None,
                             checkpoint=checkpoint)

    def test_timeout_aborts_without_scoring_and_preserves_prefix(self):
        mock = FaultyOllama(timeout)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"checkpoint.sqlite3"
            with ProbeCheckpoint(path, IDENTITY) as cp:
                with self.assertRaises(probe.ProbeInterrupted) as caught:
                    self.run_mock(mock, checkpoint=cp)
                self.assertEqual(caught.exception.reason, "TimeoutError")
                self.assertNotIn("simulated private diagnostic", str(caught.exception))
                self.assertEqual(caught.exception.case_id, probe.cases(SEED)[3]["id"])
                self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3)
                self.assertEqual(len(mock.calls), 4)
            # This represents a new externally verified idle/lease session,
            # not automatic retry on an uncertain backend.
            mock.fail_at = None
            with ProbeCheckpoint(path, IDENTITY) as cp:
                result = self.run_mock(mock, checkpoint=cp)
            self.assertEqual((result["correct"], result["complete"], result["total"]), (24,24,24))
            self.assertEqual(len(mock.calls), 25)
            self.assertEqual(len(set(mock.calls)), 24)
            self.assertFalse(result["timing_comparable"])
            self.assertIsNone(result["total_p50_ms"])

    def test_timeout_without_checkpoint_also_stops(self):
        mock = FaultyOllama(timeout)
        with self.assertRaises(probe.ProbeInterrupted):
            self.run_mock(mock)
        self.assertEqual(len(mock.calls), 4)

    def test_truncated_ollama_stream_is_not_a_model_error(self):
        mock = FaultyOllama(lambda answer: Response([
            json.dumps({"message":{"content":answer}}).encode()]))
        with self.assertRaises(probe.ProbeInterrupted) as caught:
            self.run_mock(mock)
        self.assertEqual(caught.exception.reason, "MissingTerminal")
        self.assertEqual(len(mock.calls), 4)

    def test_truncated_sse_even_with_stop_reason(self):
        class SSE:
            def __init__(self): self.calls = 0
            def open(self, request, timeout):
                self.calls += 1
                return Response([b'data: {"choices":[{"delta":{"content":"1"},"finish_reason":"stop"}]}'])
        mock = SSE()
        with self.assertRaises(probe.ProbeInterrupted) as caught:
            self.run_mock(mock, backend="llama")
        self.assertEqual(caught.exception.reason, "MissingTerminal")
        self.assertEqual(mock.calls, 1)

    def test_explicit_terminal_length_is_still_scored_incomplete(self):
        mock = FaultyOllama(lambda answer: Response([
            json.dumps({"message":{"content":answer}}).encode(),
            b'{"done":true,"done_reason":"length"}']))
        result = self.run_mock(mock)
        self.assertEqual(len(mock.calls), 24)
        self.assertEqual((result["correct"],result["complete"]), (23,23))
        self.assertEqual(result["diagnostics"], {"exact":23,"incomplete":1})

    def test_corrupt_json_stops(self):
        mock = FaultyOllama(lambda _: Response([b'{bad json']))
        with self.assertRaises(probe.ProbeInterrupted) as caught:
            self.run_mock(mock)
        self.assertEqual(caught.exception.reason, "JSONDecodeError")
        self.assertEqual(len(mock.calls), 4)

    def test_backend_error_stops(self):
        mock = FaultyOllama(lambda _: Response([b'{"error":"private model error"}']))
        with self.assertRaises(probe.ProbeInterrupted) as caught:
            self.run_mock(mock)
        self.assertEqual(caught.exception.reason, "RuntimeError")
        self.assertNotIn("private model error", str(caught.exception))
        self.assertEqual(len(mock.calls), 4)

    def test_old_checkpoint_not_reinterpreted_as_verified_transport(self):
        rows = probe.cases(SEED)
        mock = MockOllama(rows)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"previous.sqlite3"
            with ProbeCheckpoint(p, IDENTITY) as cp:
                cp.begin(rows, dict(suite_sha256=probe.fingerprint(rows),
                    base=BASE, model="test", backend="ollama", seed=SEED,
                    temperature=0, max_tokens=96, context=1024, protocol=1))
                cp.append(dict(id=rows[0]["id"],domain=rows[0]["domain"],
                    completed=False,correct=False,diagnostic="api_error"))
            with ProbeCheckpoint(p, IDENTITY) as cp:
                with self.assertRaises(ValueError):
                    self.run_mock(mock, checkpoint=cp)
                self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0],1)
            self.assertEqual(len(mock.calls),0)

if __name__ == "__main__":
    unittest.main()
