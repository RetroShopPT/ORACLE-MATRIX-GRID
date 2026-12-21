import tempfile
import unittest
from pathlib import Path
from resumable45 import Journal,workflow
from test_trial45 import FakeEngine,rows,parse
class Engine(FakeEngine):
    def train_chunk(self,r,j,identity):
        n=min(42,j.row["optimizer_updates"]+14)
        j.update(optimizer_updates=n)
        return {"optimizer_updates":n}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.out=Path(self.tmp.name)/"run";self.ident={"trial":"synthetic"};self.reads=[]
    def tearDown(self):self.tmp.cleanup()
    def read(self,s):
        self.reads.append(s);return rows(84 if s=="train" else 28)
    def test_resume_uses_baseline_once(self):
        for i in range(3):
            j=Journal.open(self.out,self.ident);e=Engine("pass");workflow(e,self.read,j,parse,self.ident)
            self.assertEqual(j.row["optimizer_updates"],14*(i+1))
            self.assertEqual("base_val" in e.calls,i==0)
            if i<2:self.assertNotIn("test",self.reads)
        self.assertEqual(self.reads.count("test"),1)
        self.assertTrue(j.row["accepted_experimental"])
        with self.assertRaises(ValueError):Journal.open(self.out,self.ident)
    def test_no_test_after_flat(self):
        for i in range(3):
            j=Journal.open(self.out,self.ident);workflow(Engine("flat"),self.read,j,parse,self.ident)
        self.assertNotIn("test",self.reads);self.assertEqual(j.row["status"],"rejected_validation")
    def test_baseline_tamper(self):
        j=Journal.open(self.out,self.ident);workflow(Engine("pass"),self.read,j,parse,self.ident)
        (self.out/"baseline.json").write_text("{}")
        with self.assertRaises(ValueError):workflow(Engine("pass"),self.read,Journal.open(self.out,self.ident),parse,self.ident)
    def test_identity_change(self):
        Journal.open(self.out,self.ident)
        with self.assertRaises(ValueError):Journal.open(self.out,{"trial":"changed"})
    def test_test_interruption_cannot_reopen(self):
        for i in range(2):
            j=Journal.open(self.out,self.ident);workflow(Engine("pass"),self.read,j,parse,self.ident)
        with self.assertRaises(RuntimeError):workflow(Engine("interrupted_test"),self.read,Journal.open(self.out,self.ident),parse,self.ident)
        with self.assertRaises(ValueError):Journal.open(self.out,self.ident)
if __name__=="__main__":unittest.main()
