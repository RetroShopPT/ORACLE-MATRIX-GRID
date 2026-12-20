import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from oracle_routing_v1.bridge import ask
from oracle_routing_v1.routing import select


class TestAdapter(unittest.TestCase):
    def test_budgets_and_no_retry(self):
        for question, tokens in (("Olá", 256), ("Debug ARM64 overflow", 512)):
            calls = []
            def fake(url, payload, timeout):
                calls.append(payload["max_tokens"])
                return {"choices": [{"message": {"content": "partial"}, "finish_reason": "length"}]}
            r = ask(fake, "http://127.0.0.1:8767", question)
            self.assertEqual(calls, [tokens])
            self.assertFalse(r["complete"])

    def test_no_remote_endpoint(self):
        with self.assertRaises(ValueError):
            ask(None, "https://example.com", "Olá")

    def test_snapshot_does_not_forward(self):
        with self.assertRaises(ValueError):
            ask(None, "", "/project org/repo@main guess")

    def test_preserve_specialist(self):
        self.assertEqual(select("Debug Python", "software"), "software")
