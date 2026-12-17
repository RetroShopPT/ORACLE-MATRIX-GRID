import unittest
from orchestrator import capacity,repo_key,atomic
from pathlib import Path
from tempfile import TemporaryDirectory
class Tests(unittest.TestCase):
    def test_disk(self): self.assertEqual(capacity(24.99,1,10)["heavy_builds"],"blocked")
    def test_disk_boundary(self):
        self.assertEqual(capacity(25,1,10)["heavy_builds"],"eligible_for_review")
        self.assertEqual(capacity(25.01,8,10)["heavy_builds"],"blocked")
    def test_load(self): self.assertEqual(capacity(100,8,10)["heavy_builds"],"blocked")
    def test_swap(self): self.assertEqual(capacity(100,1,10,2048)["heavy_builds"],"blocked")
    def test_clear(self): self.assertEqual(capacity(100,1,10)["heavy_builds"],"eligible_for_review")
    def test_remote(self):
        for u in ["https://github.com/Owner/Repo.git","git@github.com:Owner/Repo.git","ssh://git@github.com/Owner/Repo","https://secret@github.com/Owner/Repo.git"]:
            self.assertEqual(repo_key(u),"owner/repo")
        self.assertIsNone(repo_key("https://example.com/Owner/Repo"))
    def test_atomic(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"state"/"test"
            atomic(p,"first"); atomic(p,"second")
            self.assertEqual(p.read_text(),"second")
if __name__=="__main__": unittest.main()

