import subprocess,tempfile,unittest
from pathlib import Path
from olie_rag import compose,validate_refs,prompt_for
from olie_code import analyze,committed_blob,permitted
class RagCodeTests(unittest.TestCase):
    def evidence(self):return [{"id":"E1","methods":["lexical"],"excerpt":"Minimum is 25 GiB","path":"README.md","commit":"sha"}]
    def test_rag_citation(self):
        e=self.evidence()
        r=compose("minimum?",e,lambda p,n:{"generation_performed":True,"output":"25 GiB [E1]"})
        self.assertTrue(r["citations_valid"]);self.assertIn("answer",r)
        r=compose("minimum?",e,lambda p,n:{"generation_performed":True,"output":"25 [E9]"})
        self.assertFalse(r["citations_valid"]);self.assertNotIn("answer",r)
    def test_rag_fallback(self):
        r=compose("q",self.evidence(),lambda p,n:{"generation_performed":False,"status":"deferred_resource_gate"})
        self.assertEqual(r["status"],"deferred_resource_gate");self.assertFalse(r["generation_performed"])
        self.assertFalse(compose("q",[],lambda p,n:self.fail("no evidence"))["generation_performed"])
    def test_semantic_only_abstains(self):
        e=self.evidence();e[0]["methods"]=["semantic"]
        self.assertEqual(compose("q",e,lambda p,n:self.fail("no lexical match"))["status"],"insufficient_evidence")
    def test_ast_no_execution(self):
        r=analyze(b"import os\nclass A:\n def f(self):\n  raise Exception('never execute')\n","python")
        self.assertEqual(r["functions"],1);self.assertEqual(r["classes"],1)
        self.assertEqual(r["symbols"][1]["name"],"f")
    def test_lexical(self):
        r=analyze(b"struct Example {}\nfunc method() {}\n","swift")
        self.assertEqual(r["status"],"heuristic_only");self.assertEqual(len(r["symbols"]),2)
    def test_committed_blob(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);subprocess.run(["git","init","-q",d],check=True)
            p=root/"sample.py";p.write_text("def old(): pass")
            subprocess.run(["git","-C",d,"add","sample.py"],check=True)
            subprocess.run(["git","-C",d,"-c","user.name=test","-c","user.email=test@example.invalid","commit","-qm","fixture"],check=True)
            commit=subprocess.check_output(["git","-C",d,"rev-parse","HEAD"],text=True).strip()
            p.write_text("def new(): pass")
            self.assertIn(b"old",committed_blob(root,commit,"sample.py")[0])
            self.assertFalse(permitted("../secret.py"))
