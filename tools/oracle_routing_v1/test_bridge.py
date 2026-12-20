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

    def test_signed_limit_reference(self):
        for question in ("Em C, é garantido que INT_MAX + 2 dá INT_MIN?",
                         "Is INT_MIN - 7 defined in C?",
                         "Em C17, int n = INT_MAX; n + 1 é definido?"):
            result = ask(None, "", question)
            self.assertEqual(result["route"], "c-reference")
            self.assertFalse(result["generation_performed"])
            self.assertIn("6.5", result["answer"])

    def test_ambiguous_cases_go_to_gateway(self):
        from oracle_routing_v1.c_limits import explain_limit
        for q in ["Em C, INT_MAX + 1U é definido?", "Em C, INT_MAX - 1 é definido?",
                  "Em C, INT_MAX + 1L é definido?", "Is INT_MAX + 1 defined in C++?",
                  "Em C, explica com código se INT_MAX + 1 é definido?",
                  "Em C, INT_MAX + 0 é definido?", "Em C, (unsigned) INT_MAX + 1 é definido?",
                  "Em C, INT_MAX + 1.0 é definido?", "Em C, INT_MIN - 2 + 1 é definido?"]:
            self.assertIsNone(explain_limit(q), q)
