"""Staging invariants: immutable source, fail-closed hash and no overwrite."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from patch_claim_readiness import ANCHOR, GUARD, generate


class StagingTest(unittest.TestCase):
    def test_hash_and_exclusive_output(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.py"
            dst=Path(d)/"candidate.py"
            original=("def process(c,action,payload,node,now):\n"
                      "    with c:\n"+ANCHOR+"            return 1\n").encode()
            src.write_bytes(original)
            with self.assertRaisesRegex(ValueError,"unreviewed"):
                generate(src,dst)
            self.assertFalse(dst.exists())
            with patch("patch_claim_readiness.PINS",{hashlib.sha256(original).hexdigest()}):
                with self.assertRaisesRegex(ValueError,"separate"):
                    generate(src,src)
                digest=generate(src,dst)
                self.assertEqual(digest,hashlib.sha256(dst.read_bytes()).hexdigest())
                self.assertIn(GUARD.encode(),dst.read_bytes())
                with self.assertRaises(FileExistsError):
                    generate(src,dst)
            self.assertEqual(src.read_bytes(),original)

    def test_anchor_drift(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source.py"; dst=Path(d)/"candidate.py"
            src.write_bytes(b"pass\n")
            with patch("patch_claim_readiness.PINS",{hashlib.sha256(src.read_bytes()).hexdigest()}):
                with self.assertRaisesRegex(ValueError,"anchor"):
                    generate(src,dst)
            self.assertFalse(dst.exists())


if __name__=="__main__":
    unittest.main()
