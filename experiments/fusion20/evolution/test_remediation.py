import json
import tempfile
import unittest
from pathlib import Path
from remediation import repair_labels,attempt
def generate(domain,seed):
    return [{"prompt":f"{domain}-{seed}-{i}","answer":str(i),"operand_bits":8} for i in range(30)]
def trace(prompt):return {"answer":prompt.rsplit("-",1)[1]}
class TestRepair(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.path=self.root/"arm64-practice.json"
        self.pack={"practice_only":True,"domain":"arm64","seed":123,"rows":generate("arm64",123)}
    def tearDown(self):self.tmp.cleanup()
    def write(self):self.path.write_text(json.dumps(self.pack))
    def test_exact_repair(self):
        self.pack["rows"][4]["answer"]="999";self.write();before=self.path.read_bytes()
        r=repair_labels(self.path,"arm64",generate,trace)
        self.assertEqual((r["status"],r["correct_before"],r["correct_after"]),("repaired",29,30))
        self.assertEqual(json.loads(self.path.read_bytes())["rows"],generate("arm64",123))
        self.assertEqual(next((self.root/"remediation-backups").iterdir()).read_bytes(),before)
        self.assertEqual(repair_labels(self.path,"arm64",generate,trace)["status"],"healthy")
    def test_prompt_changed_blocks(self):
        self.pack["rows"][4]["prompt"]="different";self.write();before=self.path.read_bytes()
        self.assertEqual(repair_labels(self.path,"arm64",generate,trace)["status"],"blocked")
        self.assertEqual(self.path.read_bytes(),before)
    def test_reference_disagreement(self):
        self.write();before=self.path.read_bytes()
        self.assertEqual(repair_labels(self.path,"arm64",generate,lambda p:{"answer":"999"})["status"],"blocked")
        self.assertEqual(self.path.read_bytes(),before)
    def test_pause_no_write(self):
        self.pack["rows"][0]["answer"]="999";self.write();before=self.path.read_bytes()
        self.assertEqual(repair_labels(self.path,"arm64",generate,trace,lambda:False)["status"],"deferred")
        self.assertEqual(self.path.read_bytes(),before)
    def test_invalid_json_blocks(self):
        self.path.write_text("{");before=self.path.read_bytes()
        self.assertEqual(repair_labels(self.path,"arm64",generate,trace)["status"],"blocked")
        self.assertEqual(self.path.read_bytes(),before)
    def test_dedup_queue_and_one_action(self):
        weak=[["arm64","v45_translate"],["m68k","v46_ccr"]]
        self.assertEqual(attempt(self.root,{},weak,generate,trace)["status"],"remediation_queued")
        self.assertEqual(len(list((self.root/"remediation-queue").iterdir())),1)
        self.assertEqual(attempt(self.root,{},weak,generate,trace)["status"],"remediation_queued")
        self.assertEqual(attempt(self.root,{},weak,generate,trace)["status"],"no_new_action")
    def test_only_one_repair(self):
        self.pack["rows"][0]["answer"]="999";self.write()
        r=attempt(self.root,{"arm64":{"status":"review"}},[["m68k","v46_ccr"]],generate,trace)
        self.assertEqual(r["status"],"repaired")
        self.assertFalse((self.root/"remediation-queue").exists())
if __name__=="__main__":unittest.main()
