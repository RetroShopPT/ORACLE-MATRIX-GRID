from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from checkpoint_pins import AggregateAnchor, recover_pinned, capture_pin
from resumable_overlap import digest, encode, decode
from overlap_journal import verify_journal
from test_overlap_journal import fixture
from test_resume_directory import write_case
from verified_append_pin import append_and_capture

class AppendTests(unittest.TestCase):
    def setUp(self):
        self.snap,self.rs,_=fixture()
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.j=self.root/"journal";self.a=self.root/"authority"
        self.j.mkdir();self.a.mkdir()
        self.kw=dict(run_sha256="1"*64,manifest_sha256=write_case(self.j,self.snap,self.rs[:2])["manifest_sha256"],
                     anchor=AggregateAnchor(2,digest(self.rs[1]),"a"*64))
        self.prefix=self.recover()
        self.summary=self.prefix.verifier.append(self.rs[2],digest(self.rs[2]))
    def recover(self):
        return recover_pinned(self.snap,self.j,self.a,**self.kw)
    def candidate(self,**changes):
        return append_and_capture(self.snap,self.j,self.a,**dict(self.kw,
            previous_receipts=tuple(self.rs[:2]),receipt=self.rs[2],
            incremental_summary=self.summary,**changes))
    def no_pin(self):
        self.assertFalse(list(self.a.iterdir()))
    def test_exact_baseline_and_restart(self):
        with tempfile.TemporaryDirectory() as t:
            j=Path(t)/"j";a=Path(t)/"a";j.mkdir();a.mkdir()
            write_case(j,self.snap,self.rs)
            expected=capture_pin(self.snap,j,a,verified_count=3,verified_tip=digest(self.rs[2]),**self.kw)
            actual=self.candidate()
            self.assertEqual(actual,(self.summary,expected))
            self.assertEqual((a/"pin-0003.json").read_bytes(),(self.a/"pin-0003.json").read_bytes())
            self.assertEqual(self.recover().summary(),self.summary)
    def test_wrong_summary(self):
        self.summary=dict(self.summary,rows=-1)
        with self.assertRaisesRegex(ValueError,"shadow mismatch"):self.candidate()
        self.no_pin();self.assertFalse((self.j/"chunk-0003.json").exists())
    def test_wrong_receipt(self):
        obj=decode(self.rs[2]);obj["rows"]-=1
        self.rs[2]=encode(obj)
        with self.assertRaisesRegex(ValueError,"row count"):self.candidate()
        self.no_pin()
    def test_existing_unanchored_suffix(self):
        (self.j/"chunk-0003.json").write_bytes(self.rs[2])
        with self.assertRaisesRegex(ValueError,"existing journal mismatch"):self.candidate()
        self.no_pin()
    def test_unknown_entry(self):
        (self.j/"extra").write_bytes(b"")
        with self.assertRaisesRegex(ValueError,"existing journal mismatch"):self.candidate()
        self.no_pin()
    def test_missing_prefix(self):
        (self.j/"chunk-0001.json").unlink()
        with self.assertRaisesRegex(ValueError,"existing journal mismatch"):self.candidate()
        self.no_pin()
    def test_disk_mismatch(self):
        (self.j/"chunk-0001.json").write_bytes(self.rs[0]+b" ")
        with self.assertRaisesRegex(ValueError,"reference readback mismatch"):self.candidate()
        self.no_pin()
    def test_anchor_mismatch(self):
        self.kw["anchor"]=AggregateAnchor(2,"b"*64,"a"*64)
        with self.assertRaises(ValueError):self.candidate()
        self.no_pin()
    def test_interruption_after_receipt(self):
        from verified_append_pin import publish_json_once
        def interrupted(path,*args,**kw):
            if path.name.startswith("pin-"):raise RuntimeError("pause")
            return publish_json_once(path,*args,**kw)
        with patch("verified_append_pin.publish_json_once",interrupted):
            with self.assertRaisesRegex(RuntimeError,"pause"):self.candidate()
        self.no_pin()
        self.assertEqual((self.j/"chunk-0003.json").read_bytes(),self.rs[2])
        with self.assertRaisesRegex(ValueError,"suffix"):self.recover()
    def test_authority_change(self):
        from verified_append_pin import _load_authority
        n=0
        def changed(*args,**kw):
            nonlocal n
            n+=1
            r=_load_authority(*args,**kw)
            return r if n==1 else (r[0],r[1],"b"*64)
        with patch("verified_append_pin._load_authority",changed):
            with self.assertRaisesRegex(ValueError,"authority changed"):self.candidate()
        self.no_pin()

if __name__=="__main__":unittest.main()
