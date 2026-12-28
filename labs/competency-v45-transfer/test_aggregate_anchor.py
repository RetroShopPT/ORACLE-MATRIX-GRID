"""Existing aggregate receipt as trust root, no retroactive pins."""
import tempfile
from pathlib import Path
import unittest
from checkpoint_pins import AggregateAnchor, capture_pin, recover_pinned
import subprocess, sys
from resumable_overlap import digest, encode, decode
from test_overlap_journal import fixture
from test_resume_directory import write_case

class AnchorTests(unittest.TestCase):
    def setUp(self):
        self.snap,self.rs,_=fixture()
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.j=self.root/"journal"; self.a=self.root/"authority"
        self.j.mkdir();self.a.mkdir()
        self.kw=write_case(self.j,self.snap,self.rs[:2])
        self.kw={k:self.kw[k] for k in ("manifest_sha256",)}
        self.kw["run_sha256"]="1"*64
        self.anchor=AggregateAnchor(2,digest(self.rs[1]),"a"*64)
    def recover(self,**kwargs):
        return recover_pinned(self.snap,self.j,self.a,**dict(self.kw,anchor=self.anchor,**kwargs))
    def write(self,n): (self.j/f"chunk-{n:04}.json").write_bytes(self.rs[n-1])
    def pin(self,n,**kwargs):
        return capture_pin(self.snap,self.j,self.a,verified_count=n,verified_tip=digest(self.rs[n-1]),**dict(self.kw,anchor=self.anchor,**kwargs))
    def bytes(self): return {str(p.relative_to(self.root)):p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
    def test_baseline_refusal_candidate_recovery(self):
        before=self.bytes()
        with self.assertRaisesRegex(ValueError,"suffix"):recover_pinned(self.snap,self.j,self.a,**self.kw)
        p=self.recover()
        self.assertEqual(p.next_name,"chunk-0003.json")
        self.assertEqual(encode(self.snap.advance(p.previous,tip=p.tip,max_lines=40)),self.rs[2])
        self.assertEqual(before,self.bytes())
    def test_append_and_recover_no_retroactive_pins(self):
        self.write(3);h=self.pin(3)
        f=self.a/"pin-0003.json";self.assertEqual(digest(f.read_bytes()),h)
        self.assertEqual(decode(f.read_bytes())["previous_pin_sha256"],self.anchor.receipt_sha256)
        self.assertEqual([x.name for x in self.a.iterdir()],["pin-0003.json"])
        p=self.recover();self.assertEqual(p.tip,digest(self.rs[2]))
        self.assertEqual(p.verifier.summary()["receipts"],3)
    def test_unsigned_suffix(self):
        self.write(3);before=self.bytes()
        with self.assertRaisesRegex(ValueError,"suffix"):self.recover()
        self.assertEqual(before,self.bytes())
    def test_wrong_anchor_tip(self):
        with self.assertRaisesRegex(ValueError,"tip"):
            recover_pinned(self.snap,self.j,self.a,**self.kw,anchor=AggregateAnchor(2,"b"*64,"a"*64))
    def test_wrong_anchor_after_new_pin(self):
        self.write(3);self.pin(3)
        with self.assertRaisesRegex(ValueError,"record"):
            recover_pinned(self.snap,self.j,self.a,**self.kw,anchor=AggregateAnchor(2,self.anchor.tip,"b"*64))
    def test_wrong_anchor_tip_after_new_pin(self):
        self.write(3);self.pin(3)
        with self.assertRaisesRegex(ValueError,"anchor tip"):
            recover_pinned(self.snap,self.j,self.a,**self.kw,anchor=AggregateAnchor(2,"b"*64,"a"*64))
    def test_retroactive_pin_blocks(self):
        (self.a/"pin-0001.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"sequence"):self.recover()
    def test_retroactive_capture_rejected(self):
        with self.assertRaisesRegex(ValueError,"sequence"):self.pin(2)
    def test_missing_first_forward_pin(self):
        (self.a/"pin-0004.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError,"gap"):self.recover()
    def test_predecessor_cannot_be_substituted(self):
        self.write(3)
        with self.assertRaisesRegex(ValueError,"anchor tip"):
            capture_pin(self.snap,self.j,self.a,**self.kw,anchor=AggregateAnchor(2,"b"*64,"a"*64),verified_count=3,verified_tip=digest(self.rs[2]))
        self.assertFalse(list(self.a.iterdir()))
    def test_invalid_anchor(self):
        for args in ((True,"a"*64,"b"*64),(0,"a"*64,"b"*64),(2,None,"b"*64),(2,"a"*64,"x")):
            with self.subTest(args=args), self.assertRaises(ValueError):AggregateAnchor(*args)
    def test_mutated_anchor_chunk(self):
        self.write(3);self.pin(3)
        f=self.j/"chunk-0002.json";f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaises(ValueError):self.recover()
    def test_anchor_not_implicit(self):
        self.write(3);self.pin(3)
        with self.assertRaisesRegex(ValueError,"gap"):recover_pinned(self.snap,self.j,self.a,**self.kw)
    def interrupted_writer(self, pin):
        code = """from pathlib import Path
import os,sys
from checkpoint_pins import AggregateAnchor,capture_pin
from resumable_overlap import digest
from test_overlap_journal import fixture
s,rs,_=fixture()
j,a=map(Path,sys.argv[1:3])
(j/"chunk-0003.json").write_bytes(rs[2])
if sys.argv[3]=="yes":
    capture_pin(s,j,a,run_sha256="1"*64,manifest_sha256=sys.argv[4],anchor=AggregateAnchor(2,digest(rs[1]),"a"*64),verified_count=3,verified_tip=digest(rs[2]))
os._exit(17)
"""
        rc=subprocess.run([sys.executable,"-B","-c",code,str(self.j),str(self.a),"yes" if pin else "no",self.kw["manifest_sha256"]],cwd=Path(__file__).parent,timeout=10)
        self.assertEqual(rc.returncode,17)
    def test_exit_after_pin(self):
        self.interrupted_writer(True);before=self.bytes()
        self.assertEqual(self.recover().tip,digest(self.rs[2]))
        self.assertEqual(before,self.bytes())
    def test_exit_before_pin(self):
        self.interrupted_writer(False);before=self.bytes()
        with self.assertRaisesRegex(ValueError,"suffix"):self.recover()
        self.assertEqual(before,self.bytes())
if __name__=="__main__":unittest.main()
