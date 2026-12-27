"""Regression cases for stable immutable-file adoption; no real records."""
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import hourly_bundle as bundle
from bench_replay_identity import flagged_case, replacement_case


class ReplayIdentityTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "POSIX open-file replacement required")
    def test_actual_replacement_during_final_adoption(self):
        r = replacement_case(bundle)
        self.assertTrue(r["safe"])
        self.assertEqual(r["later_artifacts_created"], 0)
        self.assertTrue(r["conflicting_feedback_preserved"])
        self.assertTrue(r["anchor_unchanged"])

    def test_reparse_directory_and_artifact_flags(self):
        for name in ("root", "plans", "hours", "plan", "feedback", "audit", "hour"):
            with self.subTest(name=name):
                self.assertTrue(flagged_case(bundle, name)["safe"])

    def test_regular_exact_bytes_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"artifact"
            self.assertIsNone(bundle._read(p, 32))
            p.write_bytes(b"012345")
            self.assertEqual(bundle._read(p, 6), b"012345")

    def test_size_budget_before_open(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"artifact"
            p.write_bytes(b'123456')
            with patch("os.open", side_effect=AssertionError("oversize opened")):
                with self.assertRaises(bundle.Conflict):
                    bundle._read(p, 5)

    def test_symlink_directory_and_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root/"actual"
            real.mkdir()
            file = real/"file"
            file.write_bytes(b"123")
            try:
                (root/"dir-link").symlink_to(real, target_is_directory=True)
                (root/"file-link").symlink_to(file)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                bundle._directory(root/"dir-link")
            with self.assertRaises(bundle.Conflict):
                bundle._read(root/"file-link", 128)
            self.assertEqual(file.read_bytes(), b"123")

    def test_file_identity_missing_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"artifact"
            p.write_bytes(b"123")
            st = p.lstat()
            artificial = SimpleNamespace(st_mode=st.st_mode, st_ino=0,
                                         st_dev=st.st_dev, st_size=st.st_size,
                                         st_mtime_ns=st.st_mtime_ns)
            with patch.object(Path, "lstat", return_value=artificial):
                with self.assertRaises(bundle.Conflict):
                    bundle._read(p, 128)

    @unittest.skipUnless(os.name == "posix", "open alias semantics require POSIX")
    def test_cooperative_hardlink_cleanup_does_not_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, alias = Path(tmp)/"artifact", Path(tmp)/".result.pending"
            p.write_bytes(b"123")
            os.link(p, alias)
            original_open = os.open

            def unlink_alias(path, flags, *args, **kwargs):
                fd = original_open(path, flags, *args, **kwargs)
                if Path(path) == p:
                    alias.unlink()
                return fd

            with patch("os.open", unlink_alias):
                self.assertEqual(bundle._read(p, 3), b"123")
            self.assertFalse(alias.exists())

    def test_same_size_modification_detected_between_descriptor_stats(self):
        # Change only a real file's bytes/mtime at the second descriptor
        # stat, without replacement; ensure a stale read is not adopted.
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"artifact"
            p.write_bytes(b"123")
            before = p.stat()
            calls = 0
            fstat = os.fstat

            def mutate(fd):
                nonlocal calls
                calls += 1
                if calls == 2:
                    p.write_bytes(b"456")
                    os.utime(p, ns=(before.st_atime_ns, before.st_mtime_ns+2_000_000_000))
                return fstat(fd)

            with patch("os.fstat", mutate):
                with self.assertRaises(bundle.Conflict):
                    bundle._read(p, 3)
            self.assertEqual(calls, 2)
            self.assertEqual(p.read_bytes(), b"456")

    def test_disappearance_after_initial_lstat_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"artifact"
            p.write_bytes(b"123")
            original_open = os.open

            def disappear(path, flags, *args, **kwargs):
                if Path(path) == p:
                    p.unlink()
                return original_open(path, flags, *args, **kwargs)

            with patch("os.open", disappear):
                with self.assertRaises(bundle.Conflict):
                    bundle._read(p, 3)


if __name__ == "__main__":
    unittest.main()
