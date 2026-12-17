import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from host_engine import checked_file,file_recipe,source_summary,connect,log_run,learning
class HostTests(unittest.TestCase):
    def setUp(self):
        self.t=TemporaryDirectory(); self.p=Path(self.t.name).resolve()
    def tearDown(self): self.t.cleanup()
    def test_log(self):
        (self.p/"build.log").write_text("error: secret\nwarning: text\npassed\n")
        d=file_recipe(self.p,"build.log","log-summary")
        self.assertEqual(d["keyword_line_counts"]["error"],1); self.assertNotIn("secret",json.dumps(d))
    def test_json(self):
        (self.p/"data.json").write_text('{"value":"private"}')
        d=file_recipe(self.p,"data.json","json-summary"); self.assertEqual(d["top_count"],1); self.assertNotIn("private",json.dumps(d))
    def test_escape(self):
        for x in ["../secret","/tmp/test",".env","credentials.json"]:
            with self.assertRaises((ValueError,OSError)): checked_file(self.p,x)
    def test_link(self):
        (self.p/"real.txt").write_text("x"); (self.p/"link.txt").symlink_to(self.p/"real.txt")
        with self.assertRaises(ValueError): checked_file(self.p,"link.txt")
    def test_sources(self):
        (self.p/"a.py").write_text("x"); (self.p/".git").mkdir(); (self.p/".git"/"b.py").write_text("x")
        self.assertEqual(source_summary(self.p)["source_counts"],{".py":1})
    def test_learning(self):
        db=connect(self.p/"learn.sqlite"); log_run(db,"repo","log-summary","passed",10,1000,100); log_run(db,"repo","log-summary","failed",20,0,20)
        row=learning(db)[0]; self.assertEqual(row["observations"],2); self.assertEqual(row["successful"],1); self.assertEqual(row["mean_elapsed_ms"],15); db.close()

