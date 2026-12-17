import hashlib,tempfile,unittest
from pathlib import Path
from mlx_model import verify
class ModelTests(unittest.TestCase):
    def test_hashes(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_bytes(b'abc')
            verify(p,{'size':3,'algorithm':'sha256','hash':hashlib.sha256(b'abc').hexdigest()})
            verify(p,{'size':3,'algorithm':'git-blob-sha1','hash':hashlib.sha1(b'blob 3\0abc').hexdigest()})
            with self.assertRaises(ValueError):verify(p,{'size':3,'algorithm':'sha256','hash':'0'*64})
    def test_size(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data';p.write_bytes(b'a')
            with self.assertRaises(ValueError):verify(p,{'size':2,'algorithm':'sha256','hash':'0'*64})
