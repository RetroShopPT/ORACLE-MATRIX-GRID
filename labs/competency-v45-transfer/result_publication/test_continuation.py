"""No actual model or private artifacts; synthetic identical legacy receipts."""
import errno
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import continuation as c
from publish_once import encode

REPORT = c.digest(b"synthetic report")


def fixture(root, change=None):
    s=root/"original"
    s.mkdir()
    pins={}
    for name in c.FILES:
        data=("synthetic artifact "+name).encode()
        (s/name).write_bytes(data)
        pins[name]=c.digest(data)
    holdout=pins["holdout.json"]
    obj=dict(status="deferred",lease_acquired=False,model_evaluated=False,
             training=False,promoted=False,candidate_report_sha256=REPORT,
             holdout_sha256=holdout,completed_pairs=0,
             last_resources=dict(temp_c=40.,free_mib=7000.,util_percent=1.),
             error="lease_unavailable",lease_label="worker",lease_errno=errno.EACCES,
             utc="2020-01-01T00:00:00+00:00")
    if change:
        change(obj)
    data=encode(obj)
    (s/c.RESULT).write_bytes(data)
    return s,c.digest(data),REPORT,holdout,pins


def legacy_allows(source):
    return not (source/c.RESULT).exists()


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
    def tearDown(self):
        self.temp.cleanup()
    def args(self, change=None):
        return fixture(self.root,change)
    def reject(self, args, **kw):
        with self.assertRaises((ValueError,OSError)):
            c.prepare(*args,predecessor_finished=kw.get("finished",True))
        self.assertFalse(c.successor(*args[:2]).exists())
    def test_exact_refusal_resume(self):
        args=self.args()
        old=(args[0]/c.RESULT).read_bytes()
        self.assertFalse(legacy_allows(args[0]))
        dst, receipt=c.prepare(*args,predecessor_finished=True)
        self.assertEqual(dst,c.verify_ready(*args,predecessor_finished=True))
        self.assertEqual((args[0]/c.RESULT).read_bytes(),old)
        self.assertEqual(c.digest((dst/c.MANIFEST).read_bytes()),receipt["sha256"])
        self.assertFalse((dst/c.RESULT).exists())
        self.assertEqual(c.decode((dst/c.MANIFEST).read_bytes())["automatic_execution"],False)
    def test_terminal(self):
        self.reject(self.args(lambda o:o.update(status="evaluated",model_evaluated=True,completed_pairs=68)))
    def test_loaded(self):
        self.reject(self.args(lambda o:o.update(model_loaded=True)))
    def test_training(self):
        self.reject(self.args(lambda o:o.update(training=True)))
    def test_partial(self):
        self.reject(self.args(lambda o:o.update(completed_pairs=1)))
    def test_false_type(self):
        self.reject(self.args(lambda o:o.update(lease_acquired=0)))
    def test_wrong_lease(self):
        self.reject(self.args(lambda o:o.update(lease_label="coordinator")))
    def test_unknown_error(self):
        self.reject(self.args(lambda o:o.update(lease_errno=errno.ENOENT)))
    def test_wrong_report(self):
        self.reject(self.args(lambda o:o.update(candidate_report_sha256="0"*64)))
    def test_process_running(self):
        self.reject(self.args(),finished=False)
    def test_pause(self):
        args=self.args()
        (args[0]/"PAUSE").touch()
        self.reject(args)
    def test_pins(self):
        args=self.args()
        (args[0]/"preflight.py").write_text("different")
        self.reject(args)
    def test_duplicate_keys(self):
        args=self.args()
        path=args[0]/c.RESULT
        data=path.read_bytes().replace(b'{',b'{"status":"deferred",',1)
        path.write_bytes(data)
        self.reject((args[0],c.digest(data),*args[2:]))
    def test_collision(self):
        args=self.args()
        dst,_=c.prepare(*args,predecessor_finished=True)
        saved=(dst/c.MANIFEST).read_bytes()
        with self.assertRaises(FileExistsError):
            c.prepare(*args,predecessor_finished=True)
        self.assertEqual((dst/c.MANIFEST).read_bytes(),saved)
    def test_interruption_refuses_incomplete(self):
        args=self.args()
        with patch.object(c,"publish_json_once",side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                c.prepare(*args,predecessor_finished=True)
        dst=c.successor(*args[:2])
        self.assertTrue(dst.is_dir())
        self.assertFalse((dst/c.MANIFEST).exists())
        with self.assertRaises(OSError):
            c.verify_ready(*args,predecessor_finished=True)
        with self.assertRaises(FileExistsError):
            c.prepare(*args,predecessor_finished=True)
    def test_tampering_after_prepare(self):
        args=self.args()
        dst,_=c.prepare(*args,predecessor_finished=True)
        (dst/"preflight.py").write_text("different")
        with self.assertRaises(ValueError):
            c.verify_ready(*args,predecessor_finished=True)
    def test_manifest_type_alias(self):
        args=self.args()
        dst,_=c.prepare(*args,predecessor_finished=True)
        p=dst/c.MANIFEST
        p.write_bytes(p.read_bytes().replace(b'"automatic_execution": false',b'"automatic_execution": 0'))
        with self.assertRaises(ValueError):
            c.verify_ready(*args,predecessor_finished=True)
    def test_predecessor_after_prepare(self):
        args=self.args()
        c.prepare(*args,predecessor_finished=True)
        (args[0]/c.RESULT).write_text("{}")
        with self.assertRaises(ValueError):
            c.verify_ready(*args,predecessor_finished=True)
    def test_missing_pin(self):
        args=self.args()
        del args[-1]["preflight.py"]
        self.reject(args)
    def test_already_attempted(self):
        args=self.args()
        dst,_=c.prepare(*args,predecessor_finished=True)
        (dst/c.RESULT).write_text("{}")
        with self.assertRaises(ValueError):
            c.verify_ready(*args,predecessor_finished=True)
    def test_legacy_corrupt(self):
        args=self.args()
        p=args[0]/c.RESULT
        p.write_bytes(b"{")
        self.reject((args[0],c.digest(b"{"),*args[2:]))


if __name__=="__main__":
    unittest.main()
