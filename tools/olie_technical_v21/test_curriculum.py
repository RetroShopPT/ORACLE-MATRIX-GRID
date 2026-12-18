import unittest
from curriculum import *
class Tests(unittest.TestCase):
 def test_bank(self):
    d=bank();self.assertEqual(audit(d),audit(bank()))
 def test_batch(self):
    d=bank();b=batch(d,"cpp","2026-12-19");self.assertEqual([len(b[s]) for s in ("train","validation","test")],[40,12,16]);self.assertEqual(len({r["id"] for x in b.values() for r in x}),68)
 def test_parse(self):
    self.assertEqual(parse_answer("Answer: 42."),42);self.assertIsNone(parse_answer("4 + 2 = 6"));self.assertIsNone(parse_answer("42 or 43"))
 def test_gate(self):
    b={s:dict(exact=[False,False],semantic=[False,False]) for s in ("validation","test")}
    c={s:dict(exact=[True,False],semantic=[True,False]) for s in b}
    self.assertTrue(compare(b,c)["accepted_experimental"]);self.assertFalse(compare(c,b)["accepted_experimental"]);self.assertFalse(compare(c,c)["accepted_experimental"])
 def test_examples(self):
    self.assertEqual(example("arm64","control",7,11)[1],11);self.assertEqual(example("verilog","sequence",300,30)[1],390);self.assertEqual(example("fpga","sequence",0,3)[1],1)

 def test_split_fingerprints_and_no_train_overlap(self):
    d=bank();b=batch(d,"cpp","2026-12-19")
    from curriculum import batch_fingerprint
    stamps=batch_fingerprint(b)
    self.assertEqual(len(set(stamps.values())),3)
    self.assertEqual(stamps,batch_fingerprint(batch(d,"cpp","2026-12-19")))
    self.assertFalse(set(r["id"] for r in b["train"]) & set(r["id"] for r in b["test"]))
 def test_strict_regression_gate(self):
    baseline={s:dict(exact=[True,False],semantic=[True,False]) for s in ("validation","test")}
    candidate={s:dict(exact=[False,True],semantic=[False,True]) for s in baseline}
    self.assertFalse(compare(baseline,candidate)["accepted_experimental"])
