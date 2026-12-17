import unittest
from code_curriculum import curriculum,check
from mlx_programming import score
from project_learning import categories
class CodeTests(unittest.TestCase):
    def test_references(self):
        train,hold=curriculum();self.assertEqual(len(train),12);self.assertEqual(len(hold),8)
        self.assertTrue(all(check(r["answer"],r["answer"]) for r in train+hold))
    def test_no_code_execution(self):
        for x in ("__import__('os').system('x')","x.__class__","[x]","x**100","x << 99999","lambda: x"):
            self.assertFalse(check(x,"x"))
    def test_regression_rejected(self):
        hold=[{"family":"a","answer":"x"},{"family":"b","answer":"y"}]
        raw={"base":["x","0"],"candidate":["0","y"],"initial_loss":2,"final_loss":1,"heldout_initial_loss":2,"heldout_final_loss":1}
        self.assertEqual(score(raw,hold)["status"],"candidate_rejected")
    def test_categories(self):
        self.assertEqual(categories(["src/x.c","tests/test.py","README.md","CMakeLists.txt"]),["build and CI","documentation","test coverage"])
