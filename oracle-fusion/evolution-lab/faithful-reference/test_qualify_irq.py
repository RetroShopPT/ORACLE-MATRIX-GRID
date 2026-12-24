import unittest
from qualify_irq import TRACE, MOVE, qualify

MASKED = "eligible=0 unique=2240 synchronized=2240 moira=2240 baseline=2240 candidate=2240 hook=2240 post=2240"
ELIGIBLE = "eligible=1 unique=1344 synchronized=1344 moira=1344 baseline=0 candidate=1344 hook=1344 post=1344"
IRQ = MASKED + "\n" + ELIGIBLE
TR = "\n".join(sorted(TRACE))

class Tests(unittest.TestCase):
    def check(self, irq=IRQ, trace=TR, move=MOVE):
        return qualify(irq,trace,move)
    def test_exact(self):
        r=self.check()
        self.assertEqual((r["baseline_correct"],r["candidate_correct"]),(2240,3584))
        self.assertFalse(r["model_weight_gain_verified"])
        self.assertFalse(r["runtime_changed"])
    def test_missing(self):
        with self.assertRaises(ValueError):self.check(irq=MASKED)
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ+"\n"+ELIGIBLE)
    def test_negative_control(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ.replace("baseline=0","baseline=1344"))
    def test_failed_hook(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ.replace("hook=1344","hook=1343"))
    def test_failed_synchronization(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ.replace("synchronized=2240","synchronized=2239"))
    def test_failed_post_state(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ.replace("post=1344","post=1343"))
    def test_failed_trace(self):
        with self.assertRaises(ValueError):self.check(trace=TR.replace("agreement=512","agreement=511",1))
    def test_failed_move(self):
        with self.assertRaises(ValueError):self.check(move=MOVE.replace("moira=8192","moira=8191"))
    def test_count_repeats_separately(self):
        r=self.check()
        self.assertEqual((r["unique_irq_cases"],r["repeated_trace"],r["repeated_move"]),(3584,1024,8192))
if __name__ == "__main__":
    unittest.main()
