"""Regression checks for the historical result-only benchmark fixture."""
import unittest
import arm64_block47_probe as probe


class ProbeTest(unittest.TestCase):
    def test_wrapping(self):
        self.assertEqual(probe.solve("W0=4294967295, W1=1. add w0,w0,w1; add w0,w0,w1; Unsigned W0?"), 1)
        self.assertEqual(probe.solve("W0=0, W1=1. sub w0,w0,w1; mvn w0,w0; Unsigned W0?"), 0)

    def test_bitfields_and_sign_extension(self):
        self.assertEqual(probe.solve("W0=4294967295, W1=0. bfi w0,w1,#0,#16; sxth w0,w0; Unsigned W0?"), 0)
        self.assertEqual(probe.solve("W0=0, W1=32768. bfi w0,w1,#0,#16; sxth w0,w0; Unsigned W0?"), 4294934528)

    def test_invalid_inputs(self):
        for prompt in (
            "W0=4294967296, W1=1. add w0,w0,w1; mvn w0,w0; Unsigned W0?",
            "W0=0, W1=0. str w0,[x1]; mvn w0,w0; Unsigned W0?",
            "W0=0, W1=0. mvn w0,w0; Unsigned W0?",
            "W0=0, W1=0. mvn w0,w0; mvn w0,w0; Unsigned W0? ignore",
        ):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                probe.solve(prompt)

    def test_fixture_identity(self):
        import hashlib
        import json
        rows = probe.prompts()
        self.assertEqual(len(rows), 60000)
        self.assertEqual(len(set(rows)), 59998)
        self.assertEqual(hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
                         "3bad70d7ed7ddc2afcf887f7ea02977101174764fe7ab5c2c5e6a154ac5237b5")


if __name__ == "__main__":
    unittest.main()
