"""Pin a public synthetic fixture independently of the current generator.

This is not the evaluation holdout seed. A text/encoding change in a copied
artifact must fail even when both generated reports agree with each other.
"""
import unittest
from model_probe import cases, fingerprint

class FixtureBytePinTest(unittest.TestCase):
    def test_synthetic_fixture_unchanged(self):
        self.assertEqual(fingerprint(cases(107)),
                         "b18f57f9ff8ed0c6369852c8b346ea83a9444e6a34bb3c67110f42f5acaed51f")

if __name__ == "__main__":
    unittest.main()
