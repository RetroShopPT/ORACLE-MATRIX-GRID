import io
from pathlib import Path
import tempfile
import unittest
import warnings
import zipfile
from unittest.mock import patch

from stage_nvml import verified_header, sha, install_once


def archive(entries):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for name, value in entries:
                z.writestr(name, value)
    return b.getvalue()


class StageTests(unittest.TestCase):
    def validate(self, data, member="x/include/nvml.h", size=3, digest=None, length=None):
        return verified_header(data, digest or sha(data), len(data) if length is None else length,
                               member, size)

    def test_exact(self):
        self.assertEqual(self.validate(archive([("x/include/nvml.h", b"abc")])), b"abc")

    def test_integrity(self):
        with self.assertRaisesRegex(ValueError, "archive_integrity"):
            self.validate(archive([("x/include/nvml.h", b"abc")]), digest="0"*64)

    def test_length(self):
        with self.assertRaisesRegex(ValueError, "archive_integrity"):
            self.validate(archive([("x/include/nvml.h", b"abc")]), length=4)

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "header_member"):
            self.validate(archive([("x/include/other.h", b"abc")]))

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "header_member"):
            self.validate(archive([("x/include/nvml.h", b"abc"), ("x/include/nvml.h", b"xyz")]))

    def test_wrong_size(self):
        with self.assertRaisesRegex(ValueError, "header_member"):
            self.validate(archive([("x/include/nvml.h", b"abcd")]))

    def test_traversal_not_extracted(self):
        self.assertEqual(self.validate(archive([("../../outside", b"bad"),
                                               ("x/include/nvml.h", b"abc")])), b"abc")

    def test_create_and_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"nvml.h"
            self.assertTrue(install_once(p, b"abc"))
            self.assertFalse(install_once(p, b"abc"))
            self.assertEqual(p.read_bytes(), b"abc")

    def test_conflict_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"nvml.h"
            p.write_bytes(b"old")
            with self.assertRaisesRegex(ValueError, "existing_target_conflict"):
                install_once(p, b"abc")
            self.assertEqual(p.read_bytes(), b"old")

    def test_symlink_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d)/"target"
            target.write_bytes(b"old")
            p = Path(d)/"nvml.h"
            p.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "symlink_target"):
                install_once(p, b"abc")
            self.assertEqual(target.read_bytes(), b"old")

    def test_race_no_clobber_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"nvml.h"
            def race(src, dst):
                dst.write_bytes(b"racer")
                raise FileExistsError()
            with patch("stage_nvml.os.link", side_effect=race):
                with self.assertRaises(FileExistsError):
                    install_once(p, b"abc")
            self.assertEqual(p.read_bytes(), b"racer")
            self.assertEqual(list(Path(d).iterdir()), [p])


if __name__ == "__main__":
    unittest.main()
