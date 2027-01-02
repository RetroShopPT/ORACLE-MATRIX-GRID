"""Transport phase regression: synthetic faults through the same probe path."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from probe_failure import transport_failure_record
from test_probe_transport import FaultyOllama, timeout, BASE, IDENTITY, SEED
from test_resumable_probe import Response

class ReadTimeout(Response):
    def __iter__(self):
        yield from super().__iter__()
        raise TimeoutError("fixture-only secret")

class CloseTimeout(Response):
    def __exit__(self, *args):
        raise TimeoutError("fixture-only secret")

def terminal(answer):
    return [json.dumps({"message": {"content": answer}}).encode(),
            b'{"done":true,"done_reason":"stop"}']

class PhaseTests(unittest.TestCase):
    def check_fault(self, fault, reason, phase):
        # Three completed cases must survive; fourth must never be scored.
        mock = FaultyOllama(fault, fail_at=4)
        with tempfile.TemporaryDirectory() as d:
            with ProbeCheckpoint(Path(d)/"p.sqlite3", IDENTITY) as cp:
                with contextlib.redirect_stdout(io.StringIO()), patch.object(
                    probe.urllib.request, "build_opener", return_value=mock
                ), self.assertRaises(probe.ProbeInterrupted) as caught:
                    probe.run(BASE, "fixture", "ollama", SEED, lambda: None, checkpoint=cp)
                record = transport_failure_record(caught.exception)
                self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3)
                self.assertEqual(len(mock.calls), 4)
                self.assertFalse(record["result_admitted"])
                self.assertTrue(record["recovery_required"])
                self.assertEqual(record["transport_reason"], reason)
                self.assertNotIn("fixture-only secret", json.dumps(record))
                self.assertNotIn("case_id", record)
                self.assertEqual(record.get("transport_phase"), phase)

    def test_open_timeout(self):
        self.check_fault(timeout, "TimeoutError", "opening_response")

    def test_read_timeout_before_body(self):
        self.check_fault(lambda _: ReadTimeout([]), "TimeoutError", "reading_stream")

    def test_read_timeout_after_partial_body(self):
        self.check_fault(lambda answer: ReadTimeout(terminal(answer)[:1]),
                         "TimeoutError", "reading_stream")

    def test_finalizing_response_timeout(self):
        self.check_fault(lambda answer: CloseTimeout(terminal(answer)),
                         "TimeoutError", "finalizing_response")

    def test_missing_terminal(self):
        self.check_fault(lambda answer: Response(terminal(answer)[:1]),
                         "MissingTerminal", "missing_terminal")

    def test_malformed_phase_not_published(self):
        for phase in ("fixture-only secret", [], True, None):
            e = probe.ProbeInterrupted("private-case", "TimeoutError", 1)
            e.phase = phase
            rec = transport_failure_record(e)
            self.assertIn("transport_phase", rec)
            self.assertIsNone(rec["transport_phase"])
            self.assertNotIn("private-case", json.dumps(rec))
            self.assertNotIn("fixture-only secret", json.dumps(rec))

if __name__ == "__main__":
    unittest.main()
