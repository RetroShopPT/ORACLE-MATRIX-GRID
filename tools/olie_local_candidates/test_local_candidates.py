import json,tempfile,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
import local_candidates as c
class Tests(unittest.TestCase):
 def test_catalog(self):
  d=c.read_catalog();self.assertEqual(d["Qwen2.5-Coder-0.5B-Instruct-4bit"]["bytes"],289598875);self.assertEqual(d["Qwen3-0.6B-4bit"]["bytes"],351383618)
 def test_unsafe_license(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"c.json";d=json.loads(c.CATALOG.read_text());d["models"][0]["license"]="other";p.write_text(json.dumps(d))
   with self.assertRaises(ValueError):c.read_catalog(p)
 def test_unsafe_file(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"c.json";d=json.loads(c.CATALOG.read_text());d["models"][0]["files"]["evil.py"]=[1,"f"*40];p.write_text(json.dumps(d))
   with self.assertRaises(ValueError):c.read_catalog(p)
 def test_exact_answers(self):
  self.assertEqual(c.assess([x[2] for x in c.CASES])["passed"],12)
 def test_incomplete(self):
  with self.assertRaises(ValueError):c.assess([])
 def test_incorrect_and_no_promotion(self):
  r=c.assess(["junk"]*12);self.assertEqual(r["passed"],0);self.assertFalse(r["promoted"])
 def test_hash(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"f";p.write_bytes(b"abc");c.verify_file(p,{"size":3,"hash":hashlib.sha256(b"abc").hexdigest(),"algorithm":"sha256"})
   with self.assertRaises(ValueError):c.verify_file(p,{"size":3,"hash":"f"*64,"algorithm":"sha256"})
 def test_blocked(self):
  h={"guardian":lambda _:{"allowed":False,"reasons":["swap"]},"ready":lambda:True,"HOME":Path("/nonexistent"),"sufficient":lambda _:True}
  self.assertEqual(c.install(h,c.read_catalog()["Qwen3-0.6B-4bit"])["status"],"deferred")
  self.assertEqual(c.benchmark(h,c.read_catalog()["Qwen3-0.6B-4bit"])["status"],"deferred")
 def test_download_profile(self):
  def host(swap=5050,reasons=None):
   return {"guardian":lambda heavy:{"allowed":False,"reasons":reasons if reasons is not None else [c.SWAP_REASON],"host":{"swap_used_mib":swap,"model_install_policy":{"allowed":True,"reasons":[]}}},"sufficient":lambda _:True}
  with patch.object(c,"memory_pressure_level",return_value=1):
   self.assertTrue(c.download_gate(host())["allowed"])
   self.assertFalse(c.download_gate(host(None))["allowed"])
   self.assertFalse(c.download_gate(host(6144))["allowed"])
   self.assertFalse(c.download_gate(host(5200),5050)["allowed"])
   self.assertFalse(c.download_gate(host(reasons=[c.SWAP_REASON,"Build activity"]))["allowed"])
   self.assertFalse(c.download_gate(host(reasons=["CPU load"]))["allowed"])
   self.assertTrue(c.download_gate(host(5100),5050)["allowed"])
  with patch.object(c,"memory_pressure_level",return_value=2):
   self.assertFalse(c.download_gate(host())["allowed"])
  with patch.object(c,"memory_pressure_level",return_value=None):
   self.assertFalse(c.download_gate(host())["allowed"])
if __name__=="__main__":unittest.main()
