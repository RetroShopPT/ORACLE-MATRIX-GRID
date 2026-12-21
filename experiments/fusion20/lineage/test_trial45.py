import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from trial45 import score,qualifies,workflow,Journal,verified_json,load_split,Runtime,Deferred

def parse(v):
    if not isinstance(v,str) or not v.strip().isdigit():return None
    return int(v)
def rows(n=28):
    return [{"id":str(i),"family":"select" if i%2 else "execute","prompt":"synthetic","answer":str(i)} for i in range(n)]
class FakeEngine:
    def __init__(self,mode):
        self.mode=mode;self.calls=[]
    def evaluate(self,r,base):
        self.calls.append("base_val" if base else "candidate_val")
        vals=[x["answer"] if i<5 else "999" for i,x in enumerate(r)]
        if not base:
            if self.mode!="flat":
                vals[5:7]=["5","6"]
            if self.mode=="regression":vals[0]="999"
        return vals,1.0
    def train(self,r,journal):
        self.calls.append("train");journal.update(optimizer_updates=42)
        return {"optimizer_updates":42}
    def freeze(self):
        self.calls.append("freeze");return {"synthetic":"hash"}
    def paired(self,r):
        self.calls.append("paired")
        if self.mode=="interrupted_test":raise RuntimeError("test interruption")
        b=["999"]*len(r);c=b[:];c[:2]=["0","1"]
        return b,c,{"baseline":1.0,"candidate":1.0}
class TrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.out=Path(self.tmp.name)/"trial"
        self.j=Journal(self.out,{})
        self.read_calls=[]
    def tearDown(self):self.tmp.cleanup()
    def read(self,s):
        self.read_calls.append(s)
        return rows(84 if s=="train" else 28)
    def test_flat_never_reads_test(self):
        e=FakeEngine("flat")
        workflow(e,self.read,self.j,parse)
        self.assertEqual(self.read_calls,["train","validation"])
        self.assertEqual(e.calls,["base_val","train","candidate_val"])
        self.assertEqual(self.j.row["status"],"rejected_validation")
        self.assertFalse(self.j.row["test_opened"])
        self.assertTrue(self.j.row["training"])
    def test_regression_rejects_even_two_gains(self):
        e=FakeEngine("regression");workflow(e,self.read,self.j,parse)
        self.assertEqual(self.j.row["validation"]["gains"],2)
        self.assertEqual(self.j.row["validation"]["regressions"],1)
        self.assertNotIn("test",self.read_calls)
    def test_pass_freezes_before_test_once(self):
        e=FakeEngine("pass");workflow(e,self.read,self.j,parse)
        self.assertEqual(e.calls,["base_val","train","candidate_val","freeze","paired"])
        self.assertEqual(self.read_calls,["train","validation","test"])
        self.assertTrue(self.j.row["accepted_experimental"])
        self.assertTrue(self.j.row["test_evaluated"])
        self.assertFalse(self.j.row["promoted"])
        with self.assertRaises(ValueError):self.j.test_once()
        with self.assertRaises(FileExistsError):Journal(self.out,{})
    def test_interruption_preserves_open_marker(self):
        e=FakeEngine("interrupted_test")
        with self.assertRaises(RuntimeError):workflow(e,self.read,self.j,parse)
        self.assertTrue(json.loads((self.out/"result.json").read_bytes())["test_opened"])
        with self.assertRaises(FileExistsError):Journal(self.out,{})
    def test_baseline_persisted_before_interrupted_training(self):
        e=FakeEngine("pass")
        def stop(r,j):
            j.update(optimizer_updates=24)
            raise Deferred("gpu_temperature_limit")
        e.train=stop
        with self.assertRaises(Deferred):workflow(e,self.read,self.j,parse)
        self.assertEqual(self.j.row["baseline_validation"]["correct"],5)
        self.assertEqual(self.j.row["optimizer_updates"],24)
        self.assertNotIn("test",self.read_calls)
    def test_resource_cause_and_sample(self):
        import time
        rt=Runtime.__new__(Runtime);rt.root=Path(".")
        rt.priority=lambda:None;rt.interactive_busy=lambda root:None;rt.gate=lambda root,began:None
        for sample,reason in [((70,4000,90),"gpu_temperature_limit"),((60,599,80),"gpu_vram_reserve")]:
            rt.gpu=lambda:sample
            with self.assertRaisesRegex(Deferred,reason):rt.check(time.monotonic())
            self.assertEqual(rt.last_sample["temperature_c"],sample[0])
            self.assertEqual(rt.last_sample["free_vram_mib"],sample[1])
    def test_partial_training_rejected(self):
        e=FakeEngine("pass");e.train=lambda r,j:{"optimizer_updates":41}
        with self.assertRaises(ValueError):workflow(e,self.read,self.j,parse)
        self.assertNotIn("test",self.read_calls)
    def test_diagnostics_and_pair_score(self):
        r=rows(4);s=score(r,["0","x","","9"],["0","1","2","3"],parse)
        self.assertEqual((s["baseline"],s["candidate"],s["gains"],s["regressions"]),(1,4,3,0))
        self.assertEqual(s["baseline_diagnostics"],{"correct":1,"invalid_format":1,"empty_or_nontext":1,"wrong_numeric":1})
        self.assertTrue(qualifies(s))
    def test_protocol_hash_fail_closed(self):
        p=Path(self.tmp.name)/"p.json";p.write_bytes(b'{"x":1}')
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(verified_json(p,h),{"x":1})
        p.write_bytes(b'{"x":2}')
        with self.assertRaises(ValueError):verified_json(p,h)
    def test_split_hash_before_use(self):
        p=Path(self.tmp.name)/"train.jsonl";p.write_text(json.dumps(rows(1)[0])+"\n")
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        m={"split_sha256":{"train":h},"counts":{"train":1}}
        self.assertEqual(load_split(p.parent,m,"train"),rows(1))
        p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(ValueError):load_split(p.parent,m,"train")
if __name__=="__main__":
    unittest.main()
