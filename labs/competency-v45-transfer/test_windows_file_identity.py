"""Regression tests for a Windows path/handle ctime discrepancy."""
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import resume_directory as rd


def view(st, **changes):
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    return SimpleNamespace(**(dict((k, getattr(st, k)) for k in fields) | changes))


class FileIdentityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "receipt.json"
        self.path.write_bytes(b"synthetic")
        self.base = self.path.lstat()
        self.handle = view(self.base, st_ctime_ns=self.base.st_ctime_ns + 1)

    def test_ctime_only_cross_view(self):
        self.assertTrue(rd._same_open_file(self.base, self.handle, windows=True))
        self.assertFalse(rd._same_open_file(self.base, self.handle, windows=False))
        self.assertTrue(rd._same_open_file(self.base, self.base, windows=False))

    def test_all_shared_fields_required(self):
        for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns"):
            with self.subTest(field=key):
                altered = view(self.handle, **{key: getattr(self.handle, key) + 1})
                self.assertFalse(rd._same_open_file(self.base, altered, windows=True))

    def emulate_windows(self):
        # Do not patch os.name: pathlib and the test runner rely on it.
        original = rd._same_open_file
        return patch.object(rd, "_same_open_file",
                            side_effect=lambda a, b, **kw: original(a, b, windows=True))

    def test_readback_with_stable_discrepant_views(self):
        with self.emulate_windows(), patch.object(os, "fstat", side_effect=[self.handle, self.handle]):
            raw, identity = rd._stable_read(self.path, 100)
        self.assertEqual(raw, b"synthetic")
        self.assertEqual(identity, rd._identity(self.base))

    def test_open_handle_identity_change_rejected(self):
        for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"):
            with self.subTest(field=key), self.emulate_windows(), patch.object(
                    os, "fstat", side_effect=[self.handle, view(self.handle, **{
                        key: getattr(self.handle, key) + 1})]):
                with self.assertRaisesRegex(ValueError, "changed"):
                    rd._stable_read(self.path, 100)

    def test_path_identity_change_rejected(self):
        for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"):
            with self.subTest(field=key), self.emulate_windows(), patch.object(
                    rd, "_checked", side_effect=[self.base, view(self.base, **{
                        key: getattr(self.base, key) + 1})]), patch.object(
                    os, "fstat", side_effect=[self.handle, self.handle]):
                with self.assertRaisesRegex(ValueError, "changed"):
                    rd._stable_read(self.path, 100)

    def test_wrong_file_on_open_rejected(self):
        with self.emulate_windows(), patch.object(os, "fstat",
                return_value=view(self.handle, st_ino=self.handle.st_ino + 1)):
            with self.assertRaisesRegex(ValueError, "changed"):
                rd._stable_read(self.path, 100)

    def test_size_bound_preserved(self):
        with self.assertRaisesRegex(ValueError, "budget"):
            rd._stable_read(self.path, 1)


if __name__ == "__main__":
    unittest.main()
