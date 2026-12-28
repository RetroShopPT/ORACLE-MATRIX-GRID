import os
import tempfile
import unittest
from pathlib import Path
from resumable_overlap import Snapshot, encode, digest, decode
from overlap_journal import verify_journal
from resume_directory import qualify_directory, MANIFEST
from test_overlap_journal import fixture


def write_case(root, snap, receipts):
    m = encode(dict(source_id=snap.identity["source_id"], sha256=snap.identity["source_sha256"],
                    bytes=snap.identity["source_bytes"], engine_sha256=snap.identity["engine_sha256"],
                    candidate_sha256=snap.identity["candidate_sha256"], line_count=snap.identity["line_count"],
                    clearance=False))
    (root / MANIFEST).write_bytes(m)
    for i, raw in enumerate(receipts, 1):
        (root / f"chunk-{i:04}.json").write_bytes(raw)
    return dict(trusted_count=len(receipts), trusted_tip=digest(receipts[-1]) if receipts else None,
                manifest_sha256=digest(m))


class RestartTest(unittest.TestCase):
    def setUp(self):
        self.snap, self.rs, _ = fixture()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pins = write_case(self.root, self.snap, self.rs[:2])
    def qualify(self, **kw):
        return qualify_directory(self.snap, self.root, **dict(self.pins, **kw))
    def inventory(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
    def test_exact_continuation(self):
        before = self.inventory()
        prefix = self.qualify()
        self.assertEqual(prefix.summary(), verify_journal(self.snap,self.rs[:2],digest(self.rs[1])))
        self.assertEqual(prefix.next_name, "chunk-0003.json")
        q = encode(self.snap.advance(prefix.previous, tip=prefix.tip,max_lines=40))
        self.assertEqual(q,self.rs[2])
        self.assertEqual(prefix.verifier.append(q,digest(q)),verify_journal(self.snap,self.rs,digest(q)))
        self.assertEqual(before,self.inventory())
    def test_unpinned_suffix(self):
        p=self.root/"chunk-0003.json";p.write_bytes(self.rs[2]);before=self.inventory()
        with self.assertRaisesRegex(ValueError,"suffix"):self.qualify()
        self.assertEqual(before,self.inventory())
    def test_missing(self):
        (self.root/"chunk-0001.json").unlink()
        with self.assertRaisesRegex(ValueError,"missing"):self.qualify()
    def test_wrong_tip(self):
        with self.assertRaisesRegex(ValueError,"tip"):self.qualify(trusted_tip="f"*64)
    def test_corrupted_prefix(self):
        p=self.root/"chunk-0001.json"
        p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(ValueError):self.qualify()
    def test_unknown_entry(self):
        (self.root/"notes.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"unexpected"):self.qualify()
    def test_manifest_digest(self):
        with self.assertRaisesRegex(ValueError,"manifest pin"):self.qualify(manifest_sha256="b"*64)
    def test_manifest_scope(self):
        p=self.root/MANIFEST;m=decode(p.read_bytes());m["source_id"]=True
        p.write_bytes(encode(m))
        with self.assertRaisesRegex(ValueError,"manifest scope"):self.qualify(manifest_sha256=digest(p.read_bytes()))
    def test_wrong_source(self):
        other=Snapshot(b"",0,"a"*64,self.snap.candidates)
        with self.assertRaisesRegex(ValueError,"manifest scope"):
            qualify_directory(other,self.root,**self.pins)
    def test_bad_pins(self):
        for kw in (dict(trusted_count=True),dict(trusted_count=-1),dict(trusted_count=8193),
                   dict(trusted_tip=None),dict(trusted_count=0),dict(manifest_sha256="bad")):
            with self.subTest(kw=kw),self.assertRaises(ValueError):self.qualify(**kw)
    def test_file_kind(self):
        p=self.root/"chunk-0001.json";p.unlink();p.mkdir()
        with self.assertRaisesRegex(ValueError,"file type"):self.qualify()
    def test_symlink(self):
        p=self.root/"chunk-0001.json";p.unlink()
        try:p.symlink_to(self.root/"chunk-0002.json")
        except OSError:self.skipTest("symlink not available")
        with self.assertRaisesRegex(ValueError,"file type"):self.qualify()
    def test_cancel_no_writes(self):
        before=self.inventory();calls=0
        def guard():
            nonlocal calls
            calls+=1
            if calls==8:raise RuntimeError("pause")
        with self.assertRaisesRegex(RuntimeError,"pause"):
            qualify_directory(self.snap,self.root,**self.pins,guard=guard)
        self.assertEqual(before,self.inventory());self.qualify()
    def test_directory_change(self):
        # Change a known entry after it was read; independent final tip does not
        # excuse a concurrent write to the persisted file.
        calls=0
        def guard():
            nonlocal calls
            calls+=1
            if calls==15:
                p=self.root/"chunk-0001.json";p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            qualify_directory(self.snap,self.root,**self.pins,guard=guard)
    def test_empty_and_complete(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);s=Snapshot(b"",0,"a"*64,self.snap.candidates)
            pins=write_case(root,s,[])
            p=qualify_directory(s,root,**pins)
            self.assertEqual((p.previous,p.tip,p.next_name),(None,None,"chunk-0001.json"))
            final=encode(s.advance());pins=write_case(root,s,[final])
            p=qualify_directory(s,root,**pins)
            self.assertTrue(p.summary()["complete"]);self.assertIsNone(p.next_name)
    def test_oversize(self):
        (self.root/"chunk-0001.json").write_bytes(b"x"*(1024*1024+1))
        with self.assertRaisesRegex(ValueError,"budget"):self.qualify()
if __name__=="__main__":unittest.main()
