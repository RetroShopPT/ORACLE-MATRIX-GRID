import tempfile,unittest
from pathlib import Path
from studio import worker_params
class TestStudio(unittest.TestCase):
 def test_valid(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);ca=root/"ca.pem";key=root/"node.key";ca.touch();key.touch()
   p=worker_params("windows-01","100.64.10.2",str(ca),str(key),str(root))
   self.assertEqual(p[:2],("100.64.10.2",9443));self.assertEqual(p[4],"windows-01")
 def test_public_rejected(self):
  with self.assertRaises(ValueError):worker_params("windows-01","8.8.8.8","","","")
 def test_unknown_node(self):
  with self.assertRaises(ValueError):worker_params("unknown","100.64.10.2","","","")
 def test_missing_files(self):
  with self.assertRaises(ValueError):worker_params("windows-02","100.64.10.2","relative","relative","relative")
if __name__=="__main__":unittest.main()
