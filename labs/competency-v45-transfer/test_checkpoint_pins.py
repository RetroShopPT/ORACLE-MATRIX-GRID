import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from checkpoint_pins import capture_pin, recover_pinned
from resumable_overlap import encode, digest, decode
from test_overlap_journal import fixture
from test_resume_directory import write_case

RUN = "1" * 64

class PinTests(unittest.TestCase):
    def setUp(self):
        self.snap,self.rs,_=fixture()
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.j=self.root/"journal";self.a=self.root/"authority"
        self.j.mkdir();self.a.mkdir()
        self.pins=write_case(self.j,self.snap,[])
    def kw(self):
        return dict(run_sha256=RUN,manifest_sha256=self.pins["manifest_sha256"])
    def write(self,n):
        (self.j/f"chunk-{n:04}.json").write_bytes(self.rs[n-1])
    def pin(self,n,**kw):
        return capture_pin(self.snap,self.j,self.a,verified_count=n,verified_tip=digest(self.rs[n-1]),**dict(self.kw(),**kw))
    def recover(self,**kw):
        return recover_pinned(self.snap,self.j,self.a,**dict(self.kw(),**kw))
    def all_bytes(self):
        return {str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
    def test_empty(self):
        self.assertEqual(self.recover().next_name,"chunk-0001.json")
    def test_resume_without_aggregate(self):
        self.write(1);self.pin(1);self.write(2);self.pin(2)
        before=self.all_bytes()
        p=self.recover()
        self.assertEqual(p.next_name,"chunk-0003.json")
        self.assertEqual(encode(self.snap.advance(p.previous,tip=p.tip,max_lines=40)),self.rs[2])
        self.assertEqual(before,self.all_bytes())
    def test_no_pin(self):
        self.write(1)
        with self.assertRaisesRegex(ValueError,"suffix"):self.recover()
    def test_orphan(self):
        self.write(1);self.pin(1);self.write(2)
        before=self.all_bytes()
        with self.assertRaisesRegex(ValueError,"suffix"):self.recover()
        self.assertEqual(before,self.all_bytes())
    def test_duplicate(self):
        self.write(1);self.pin(1);before=self.all_bytes()
        with self.assertRaisesRegex(ValueError,"sequence"):self.pin(1)
        self.assertEqual(before,self.all_bytes())
    def test_gap(self):
        self.write(1);self.write(2)
        with self.assertRaisesRegex(ValueError,"sequence"):self.pin(2)
    def test_wrong_tip(self):
        self.write(1)
        with self.assertRaisesRegex(ValueError,"tip"):
            capture_pin(self.snap,self.j,self.a,verified_count=1,verified_tip="b"*64,**self.kw())
        self.assertFalse(list(self.a.iterdir()))
    def test_wrong_run(self):
        self.write(1);self.pin(1)
        with self.assertRaisesRegex(ValueError,"record"):self.recover(run_sha256="2"*64)
    def test_wrong_manifest(self):
        self.write(1);self.pin(1)
        with self.assertRaisesRegex(ValueError,"record"):self.recover(manifest_sha256="2"*64)
    def test_corrupt_pin(self):
        self.write(1);self.pin(1);self.write(2);self.pin(2)
        f=self.a/"pin-0001.json";f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"record"):self.recover()
    def test_bad_chain(self):
        self.write(1);self.pin(1);self.write(2);self.pin(2)
        f=self.a/"pin-0002.json";q=decode(f.read_bytes());q["previous_pin_sha256"]=None;f.write_bytes(encode(q))
        with self.assertRaisesRegex(ValueError,"record"):self.recover()
    def test_missing_pin(self):
        self.write(1);self.pin(1);self.write(2);self.pin(2)
        (self.a/"pin-0001.json").unlink()
        with self.assertRaisesRegex(ValueError,"gap"):self.recover()
    def test_mutated_chunk(self):
        self.write(1);self.pin(1)
        p=self.j/"chunk-0001.json";p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"tip"):self.recover()
    def test_pending_never_pin(self):
        self.write(1);self.pin(1)
        (self.a/".result-abcd.pending").write_bytes(b"partial")
        before=self.all_bytes()
        self.assertEqual(self.recover().next_name,"chunk-0002.json");self.assertEqual(before,self.all_bytes())
    def test_unexpected_authority_entry(self):
        (self.a/"pin-foo.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"unexpected"):self.recover()
    def test_separate(self):
        with self.assertRaisesRegex(ValueError,"separate"):
            recover_pinned(self.snap,self.j,self.j,**self.kw())
        a=self.j/"other";a.mkdir()
        with self.assertRaisesRegex(ValueError,"separate"):
            recover_pinned(self.snap,self.j,a,**self.kw())
    def test_cancel(self):
        self.write(1);before=self.all_bytes()
        def guard():raise RuntimeError("pause")
        with self.assertRaisesRegex(RuntimeError,"pause"):self.pin(1,guard=guard)
        self.assertEqual(before,self.all_bytes())
    def test_symlink(self):
        try:(self.a/"pin-0001.json").symlink_to(self.j/"source-manifest-private.json")
        except OSError:self.skipTest("symlink not available")
        with self.assertRaisesRegex(ValueError,"file type"):self.recover()
    def test_authority_changes_after_qualification(self):
        import checkpoint_pins
        self.write(1);self.pin(1);self.write(2)
        original=checkpoint_pins.qualify_directory
        def change(*args,**kw):
            result=original(*args,**kw)
            f=self.a/"pin-0001.json"
            f.write_bytes(f.read_bytes()+b" ")
            return result
        with patch.object(checkpoint_pins,"qualify_directory",side_effect=change):
            with self.assertRaisesRegex(ValueError,"changed"):self.pin(2)
        self.assertFalse((self.a/"pin-0002.json").exists())
    def test_invalid_count(self):
        for bad in (True,0,-1,8193):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                capture_pin(self.snap,self.j,self.a,verified_count=bad,verified_tip="b"*64,**self.kw())
if __name__=="__main__":unittest.main()
