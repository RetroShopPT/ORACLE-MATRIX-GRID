import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import neural_engine as n
class NeuralTests(unittest.TestCase):
    def test_domain_teacher(self):
        for x,y in n.rows():
            self.assertEqual(y,int(x[0] and (x[1] or x[2] and x[3])))
    def test_training_fixture(self):
        result=n.train()
        self.assertTrue(result["passed"])
        self.assertEqual(result["domain_correct"],16)
        self.assertEqual(result["holdout_correct"],4)
        self.assertLess(result["final_training_loss"],result["initial_training_loss"])
    def test_interrupt(self):
        self.assertEqual(n.train(lambda:False)["status"],"deferred_during_training")
    def test_resource_gate(self):
        with tempfile.TemporaryDirectory() as d,patch.object(n,"eligible",return_value=False):
            self.assertEqual(n.cycle(Path(d),Path(d))["status"],"deferred")
    def test_input_validation(self):
        with self.assertRaises(ValueError):n.forward(n.initialize(),[1,2,0,1])
    def test_epoch_cap(self):
        with self.assertRaises(ValueError):n.train(epochs=501)

class ModelMetricsTests(unittest.TestCase):
    def test_only_live_results(self):
        import model_benchmarks as b
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);self.assertFalse(b.record({"status":"approval_required"},p))
            with patch.object(b,"disk_floor_ok",return_value=True):
                self.assertTrue(b.record({"network":True,"provider":"gemini","model":"gemini-test","status":"validated_synthetic_answer","elapsed_ms":4.2},p))
            self.assertEqual(b.summary(p)["total"],1)
            raw=(p/"model-benchmarks.json").read_text()
            self.assertNotIn("api_key",raw)
