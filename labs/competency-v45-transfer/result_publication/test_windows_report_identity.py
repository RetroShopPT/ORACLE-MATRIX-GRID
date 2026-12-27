"""Platform regression for the CPython 3.12 Windows stat contract."""
from pathlib import Path
from types import SimpleNamespace
import os,tempfile,unittest
from hourly_membership import _identity, _read_report, ScanError
def st(**kw):
    d=dict(st_dev=1,st_ino=2,st_size=3,st_mtime_ns=4,st_ctime_ns=5,st_birthtime_ns=6)
    return SimpleNamespace(**(d|kw))
class WindowsIdentity(unittest.TestCase):
    def test_ctime_jitter(self):
        self.assertEqual(_identity(st(),windows=True),_identity(st(st_ctime_ns=7),windows=True))
        self.assertNotEqual(_identity(st(),windows=False),_identity(st(st_ctime_ns=7),windows=False))
    def test_changes_detected(self):
        for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_birthtime_ns'):
            with self.subTest(field=k):
                self.assertNotEqual(_identity(st(),windows=True),_identity(st(**{k:99}),windows=True))
    def test_missing_identity(self):
        for v in (st(st_ino=0),st(st_birthtime_ns=None)):
            with self.assertRaises(ScanError): _identity(v,windows=True)
    @unittest.skipUnless(os.name=="nt","native Windows required")
    def test_actual_windows_read_after_utime(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(64):
                p=Path(d)/str(i);p.write_bytes(b'abc')
                os.utime(p, ns=(1234567890000000000,1234567890000000000))
                self.assertEqual(_read_report(p,p.lstat(),3),b'abc')
