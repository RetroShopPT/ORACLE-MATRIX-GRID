import unittest
from mlx_technology import curriculum, check, score, EXAMPLES
class TechnologyTest(unittest.TestCase):
    def test_curriculum(self):
        tr,ho=curriculum(set(EXAMPLES))
        self.assertEqual(len(tr),21)
        self.assertEqual(len(ho),21)
        self.assertFalse({x["prompt"] for x in tr}&{x["prompt"] for x in ho})
        self.assertEqual({x["family"] for x in tr},set(EXAMPLES))
        self.assertTrue(all(0<=int(x["answer"])<=255 for x in tr+ho))
    def test_exclusion(self):
        tr,ho=curriculum({"ARM64"})
        self.assertEqual(len(tr),3); self.assertEqual(len(ho),3)
        self.assertTrue(all(x["family"]=="ARM64" for x in tr+ho))
    def test_numeric_only(self):
        self.assertTrue(check(" 255\n","255"))
        self.assertFalse(check("255 because...","255"))
        self.assertFalse(check("256","255"))
    def test_regression_rejected(self):
        hold=[{"family":"Swift","answer":"1"},{"family":"ARM64","answer":"2"}]
        raw={"base":["1","0"],"candidate":["0","2"],"initial_loss":2,"final_loss":1,"heldout_initial_loss":2,"heldout_final_loss":1}
        self.assertEqual(score(raw,hold)["status"],"candidate_rejected")
        raw["candidate"]=["1","2"]
        self.assertEqual(score(raw,hold)["status"],"validated_candidate")
        self.assertFalse(score(raw,hold)["promoted"])
