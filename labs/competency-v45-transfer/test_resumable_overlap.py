import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from numeric_overlap import Screen, ScreenLimit
from resumable_overlap import Snapshot, encode, digest, decode
from bench_numeric_overlap import fixtures

ENGINE="a"*64

class ResumableTests(unittest.TestCase):
    def setUp(self):
        self.c,self.rows,self.want=fixtures()
        self.raw=b"\r\n".join(encode(r).rstrip(b"\n") for r in self.rows)+b"\r\n\r\n"
    def snapshot(self,raw=None,c=None,id=0,engine=ENGINE):
        return Snapshot(self.raw if raw is None else raw,id,engine,self.c if c is None else c)
    def finish(self,s,chunk):
        p=None;tip=None;steps=0
        while True:
            current=s.advance(p,tip=tip,max_lines=chunk);steps+=1
            self.assertEqual(current["previous_sha256"],tip)
            p=encode(current);tip=digest(p)
            if current["complete"]:return current,steps
    def test_same_exact_numeric_sets_all_partitions(self):
        ref=Screen(self.c)
        for r in self.rows:ref.add(r)
        for chunk in (1,7,32,120,8192):
            s,_=self.finish(self.snapshot(),chunk)
            self.assertEqual((s["rows"],set(s["exact"]),set(s["numeric"])),(ref.rows,ref.exact,ref.numeric))
            self.assertFalse(s["clearance"])
    def test_resume_new_instance(self):
        p=self.snapshot().advance(max_lines=60);raw=encode(p);h=digest(raw)
        s=self.snapshot().advance(raw,tip=h,max_lines=8192)
        self.assertTrue(s["complete"]);self.assertEqual(s["rows"],120)
        self.assertEqual(set(s["exact"])|set(s["numeric"]),self.want)
    def test_interruption_preserves_old_tip(self):
        p=encode(self.snapshot().advance(max_lines=50));h=digest(p)
        calls=0
        def stop():
            nonlocal calls
            calls+=1
            if calls==3:raise RuntimeError("pause")
        with self.assertRaises(RuntimeError): self.snapshot().advance(p,tip=h,max_lines=70,guard=stop)
        self.assertEqual(digest(p),h)
        self.assertEqual(self.snapshot().advance(p,tip=h,max_lines=8192)["rows"],120)
    def test_source_mutation_or_scope_refused(self):
        p=encode(self.snapshot().advance(max_lines=20));h=digest(p)
        for s in (self.snapshot(raw=self.raw+b" "),self.snapshot(id=1),self.snapshot(engine="b"*64),self.snapshot(c=self.c[:-1])):
            with self.assertRaisesRegex(ValueError,"checkpoint scope"):s.advance(p,tip=h)
    def test_wrong_tip_or_bad_flags(self):
        p=self.snapshot().advance(max_lines=20)
        with self.assertRaisesRegex(ValueError,"checkpoint pin"): self.snapshot().advance(encode(p),tip="0"*64)
        for k,v in (("next_line",999),("rows",-1),("exact",["unknown"]),("clearance",True),("complete",True),("previous_sha256","bad")):
            q=dict(p,**{k:v});b=encode(q)
            with self.assertRaises(ValueError):self.snapshot().advance(b,tip=digest(b))
    def test_invalid_line_no_completed_checkpoint(self):
        for bad in (b'{',b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":1.5}',b'\xff',b' '*131073):
            raw=encode(self.rows[0])+bad+b"\n"
            s=self.snapshot(raw=raw); p=encode(s.advance(max_lines=1));h=digest(p)
            with self.assertRaises((ValueError,UnicodeError,ScreenLimit)):s.advance(p,tip=h)
            self.assertEqual(decode(p)["next_line"],1)
    def test_completed_not_replayed(self):
        p=encode(self.snapshot().advance(max_lines=8192))
        with self.assertRaisesRegex(ValueError,"already completed"):self.snapshot().advance(p,tip=digest(p))
    def test_empty_and_blank_only(self):
        for raw in (b"",b"\r\n\n "):
            p=self.snapshot(raw=raw).advance()
            self.assertTrue(p["complete"]); self.assertEqual(p["rows"],0);self.assertFalse(p["clearance"])
    def test_row_pair_does_not_cross_batch(self):
        c=[("a","carry?",17,19)]
        s=self.snapshot(raw=b'{"x":17}\n{"x":19}\n',c=c)
        p=encode(s.advance(max_lines=1));r=s.advance(p,tip=digest(p))
        self.assertEqual(r["numeric"],[])
    def test_real_process_exit_preserves_previous_receipt(self):
        # The receipt is written once by this harness, then read by a separate
        # process. Simulate abrupt exit during the next chunk before publishing.
        script = """
import os,sys
from pathlib import Path
from resumable_overlap import Snapshot,encode,digest
from bench_numeric_overlap import fixtures
root=Path(sys.argv[1]);tip=sys.argv[2];mode=sys.argv[3]
old=(root/"committed.json").read_bytes()
s=Snapshot((root/"source.jsonl").read_bytes(),0,"a"*64,fixtures()[0])
calls=0
def guard():
    global calls
    calls+=1
    if mode=="crash" and calls==3:os._exit(79)
result=s.advance(old,tip=tip,max_lines=8192,guard=guard)
sys.stdout.buffer.write(encode(result))
"""
        with TemporaryDirectory() as d:
            root=Path(d);(root/"source.jsonl").write_bytes(self.raw)
            p=encode(self.snapshot().advance(max_lines=50));h=digest(p)
            with (root/"committed.json").open("xb") as f:f.write(p)
            cmd=[sys.executable,"-c",script,d,h]
            crash=subprocess.run(cmd+["crash"],cwd=Path(__file__).parent,capture_output=True,timeout=10)
            self.assertEqual(crash.returncode,79)
            self.assertEqual(crash.stdout,b"")
            self.assertEqual((root/"committed.json").read_bytes(),p)
            fresh=subprocess.run(cmd+["resume"],cwd=Path(__file__).parent,capture_output=True,check=True,timeout=10)
            result=decode(fresh.stdout)
            self.assertTrue(result["complete"])
            self.assertEqual(result["rows"],120)
            self.assertEqual(set(result["exact"])|set(result["numeric"]),self.want)
    def test_bounds_and_wrong_type(self):
        for size in (0,-1,8193,True):
            with self.assertRaises(ValueError):self.snapshot().advance(max_lines=size)
        with self.assertRaises(ValueError):self.snapshot().advance(tip="1"*64)
        with self.assertRaises(ValueError):self.snapshot(engine="invalid")

if __name__=="__main__":unittest.main()
