import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from recovery_snapshot import capture_reports,materialize_snapshot
from hourly_membership import ScanError
class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)/"runs"; self.root.mkdir()
        (self.root/"a").mkdir(); (self.root/"b").mkdir()
        self.file=self.root/"a"/"report.json"
        self.file.write_bytes(b'{"a":1}\n')
        os.utime(self.file,ns=(1234567890000000000,1234567890000000000))
        self.dst=Path(self.temp.name)/"stage"
    def tearDown(self): self.temp.cleanup()
    def test_bytes_and_times(self):
        rows=capture_reports(self.root)
        self.assertEqual(len(rows),2)
        self.assertEqual(materialize_snapshot(rows,self.dst),2)
        self.assertEqual((self.dst/"a"/"report.json").read_bytes(),self.file.read_bytes())
        self.assertEqual((self.dst/"a"/"report.json").stat().st_mtime_ns,self.file.stat().st_mtime_ns)
        self.assertFalse((self.dst/"b"/"report.json").exists())
    def test_budget(self):
        with self.assertRaises(ScanError): capture_reports(self.root,max_total_bytes=1)
        with self.assertRaises(ScanError): capture_reports(self.root,max_entries=1)
    def test_guard(self):
        def stop(): raise RuntimeError("pause")
        with self.assertRaises(RuntimeError): capture_reports(self.root,guard=stop)
        self.assertFalse(self.dst.exists())
    def test_no_overwrite(self):
        rows=capture_reports(self.root); materialize_snapshot(rows,self.dst)
        with self.assertRaises(FileExistsError): materialize_snapshot(rows,self.dst)
    def test_reject_unsafe_name(self):
        with self.assertRaises(ValueError): materialize_snapshot([("../escape",b"x",0)],self.dst)
        self.assertFalse((self.dst.parent/"escape").exists())
    def test_source_mutation(self):
        changed = False
        def change():
            nonlocal changed
            if not changed:
                (self.root/"new").mkdir()
                changed = True
        with self.assertRaisesRegex(ScanError,"directory_changed"):
            capture_reports(self.root,guard=change)
