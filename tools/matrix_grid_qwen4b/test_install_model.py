import hashlib,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import io
import install_model as m
class Response(io.BytesIO):
 def geturl(self):return "https://huggingface.co/example"
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def mocked(self,data):
  return patch.multiple(m,SIZE=3,SHA=hashlib.sha256(b"abc").hexdigest())
 def test_install(self):
  with self.mocked(b"abc"),patch.object(m,"disk_ok",return_value=True),patch.object(m.urllib.request,"urlopen",return_value=Response(b"abc")):
   self.assertEqual(m.install(self.folder)["status"],"downloaded_verified_not_benchmarked")
   self.assertEqual(m.install(self.folder)["status"],"already_verified")
 def test_hash_rejected(self):
  with self.mocked(b"bad"),patch.object(m,"disk_ok",return_value=True),patch.object(m.urllib.request,"urlopen",return_value=Response(b"bad")):
   with self.assertRaises(ValueError):m.install(self.folder)
   self.assertEqual(list(self.folder.iterdir()),[])
 def test_floor(self):
  with patch.object(m,"disk_ok",return_value=False):
   with self.assertRaises(ValueError):m.install(self.folder)
 def test_preserve_existing(self):
  p=self.folder/m.NAME;p.write_bytes(b"old")
  with self.mocked(b"old"),patch.object(m,"disk_ok",return_value=True):
   with self.assertRaises(ValueError):m.install(self.folder)
  self.assertEqual(p.read_bytes(),b"old")
if __name__=="__main__":unittest.main()
