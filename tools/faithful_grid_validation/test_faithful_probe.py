import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import faithful_probe as probe


class ProbeTests(unittest.TestCase):
    def test_exact_pass(self):
        self.assertTrue(probe.classify_pair(1, probe.NEGATIVE+"\n", 0,
                                            probe.POSITIVE+"\n"))

    def test_reject_timeout_and_wrong_baseline(self):
        for rc in (0, 2, 124, 137):
            self.assertFalse(probe.classify_pair(rc, probe.NEGATIVE, 0,
                                                 probe.POSITIVE))

    def test_reject_candidate_failed_with_pass_text(self):
        self.assertFalse(probe.classify_pair(1, probe.NEGATIVE, 1, probe.POSITIVE))

    def test_reject_partial_or_extra_success(self):
        for text in ("PASS", probe.POSITIVE.replace("1024", "1023"),
                     probe.POSITIVE+"\nFAIL", probe.POSITIVE.replace("192", "0")):
            self.assertFalse(probe.classify_pair(1, probe.NEGATIVE, 0, text))

    def test_reject_unrelated_baseline_failure(self):
        self.assertFalse(probe.classify_pair(1, "segmentation fault", 0, probe.POSITIVE))

    def test_blob_check_and_changed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"a.c").write_bytes(b"test\n")
            with patch.dict(probe.SOURCE_BLOBS,
                            {"a.c": probe.git_blob(b"test\n")}, clear=True):
                self.assertEqual(probe.verified_sources(root)["a.c"], b"test\n")
                (root/"a.c").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    probe.verified_sources(root)

    def test_missing_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(probe.SOURCE_BLOBS,
                            {"a.c": probe.git_blob(b"test")}, clear=True):
                with self.assertRaisesRegex(ValueError, "missing"):
                    probe.verified_sources(root)
                (root/"other").write_bytes(b"test")
                (root/"a.c").symlink_to(root/"other")
                with self.assertRaisesRegex(ValueError, "non-regular"):
                    probe.verified_sources(root)


if __name__ == "__main__":
    unittest.main()
