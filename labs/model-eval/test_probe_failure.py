"""Regression witness: one transport path, distinct failures, no private data."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import model_probe as probe
from probe_checkpoint import ProbeCheckpoint
from test_probe_transport import FaultyOllama, timeout, BASE, IDENTITY, SEED
from test_probe_wire import wire_fixture as fixture, SEED as WIRE_SEED
from test_resumable_probe import Response
from probe_failure import transport_failure_record


def compare_failure(exc, expected):
    # Previous supervision's actual evidence collapsed all failures to one type.
    before = {"status": "uncertain_backend:" + type(exc).__name__}
    after = transport_failure_record(exc)
    assert before == {"status": "uncertain_backend:ProbeInterrupted"}
    assert after["transport_reason"] == expected
    assert after["elapsed_ms"] is not None
    assert after["result_admitted"] is False
    assert after["recovery_required"] is True
    assert not any(key in after for key in ("case_id", "prompt", "answer", "seed"))
    return before, after


class FailureEvidenceTest(unittest.TestCase):
    def test_mock_timeout_json_and_api_error(self):
        for fault, reason in (
            (timeout, "TimeoutError"),
            (lambda _: Response([b'{bad json']), "JSONDecodeError"),
            (lambda _: Response([b'{"error":"private model error"}']), "RuntimeError"),
        ):
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as d:
                mock = FaultyOllama(fault, fail_at=1)
                with ProbeCheckpoint(Path(d)/"p.sqlite3", IDENTITY) as cp:
                    with contextlib.redirect_stdout(io.StringIO()), patch.object(
                        probe.urllib.request, "build_opener", return_value=mock
                    ), self.assertRaises(probe.ProbeInterrupted) as caught:
                        probe.run(BASE, "fixture", "ollama", SEED, lambda: None, checkpoint=cp)
                    _, after = compare_failure(caught.exception, reason)
                    self.assertNotIn("private", json.dumps(after))
                    self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 0)
                    self.assertEqual(len(mock.calls), 1)

    def test_real_loopback_wire_errors(self):
        for mode, reason in (("503", "HTTPError"), ("missing-terminal", "MissingTerminal"),
                             ("broken-chunk", "IncompleteRead")):
            with self.subTest(mode=mode), fixture(mode) as (base, calls), tempfile.TemporaryDirectory() as d:
                with ProbeCheckpoint(Path(d)/"p.sqlite3", IDENTITY) as cp:
                    with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(probe.ProbeInterrupted) as caught:
                        probe.run(base, "fixture", "ollama", WIRE_SEED, lambda: None, checkpoint=cp)
                    _, after = compare_failure(caught.exception, reason)
                    self.assertNotIn("fixture-only diagnostic", json.dumps(after))
                    self.assertEqual(cp.db.execute("SELECT COUNT(*) FROM cases").fetchone()[0], 3)
                    self.assertEqual(len(calls), 4)

    def test_malformed_fields_fail_closed(self):
        for duration in (float("nan"), float("inf"), -1, True, "4", 10**400):
            with self.subTest(duration=type(duration).__name__):
                after = transport_failure_record(probe.ProbeInterrupted("private-case", "private-reason", duration))
                self.assertEqual(after["transport_reason"], "UnknownTransportError")
                self.assertIsNone(after["elapsed_ms"])
                self.assertNotIn("private", json.dumps(after))
                self.assertTrue(after["recovery_required"])

    def test_other_errors_never_reclassified(self):
        with self.assertRaises(TypeError):
            transport_failure_record(probe.ResidencyDeferred("not dispatched"))


if __name__ == "__main__":
    unittest.main()
