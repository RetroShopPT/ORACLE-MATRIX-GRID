import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from disk_audit import inspect,report
class DiskAuditTests(unittest.TestCase):
    def test_absent(self):
        with TemporaryDirectory() as d:
            self.assertEqual(inspect(Path(d),"cache","absent","note")["state"],"absent")
    def test_symlink(self):
        with TemporaryDirectory() as d:
            p=Path(d).resolve(); (p/"real").mkdir(); (p/"link").symlink_to(p/"real",target_is_directory=True)
            self.assertEqual(inspect(p,"cache","link","note")["state"],"excluded_noncanonical")
    def test_readonly(self):
        with TemporaryDirectory() as d:
            p=Path(d).resolve(); (p/"cache").mkdir(); f=p/"cache"/"sample"; f.write_bytes(b"test")
            r=inspect(p,"cache","cache","note")
            self.assertEqual(r["state"],"review_required"); self.assertTrue(f.exists())

