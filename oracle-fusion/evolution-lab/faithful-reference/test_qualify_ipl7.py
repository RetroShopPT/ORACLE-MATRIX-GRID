import unittest
from qualify_ipl7 import qualify,REG_IRQ,REG_TRACE
OFF="""difference phase=held sync=1 hook=0 post=0
difference phase=rearm sync=0 hook=1 post=0
scenarios=2240 ack_enabled=0 ack_good=0
phase=first total=2240 sync=2240 moira=2240 raw=0 hook=2240 post=2240 mask_rule=1792 edge_rule=2240 agreement=2240
phase=held total=2240 sync=2240 moira=2240 raw=0 hook=0 post=0 mask_rule=2240 edge_rule=2240 agreement=0
phase=rearm total=2240 sync=0 moira=2240 raw=0 hook=0 post=0 mask_rule=0 edge_rule=2240 agreement=0
"""
ON="""scenarios=2240 ack_enabled=1 ack_good=2240
phase=first total=2240 sync=2240 moira=2240 raw=0 hook=2240 post=2240 mask_rule=1792 edge_rule=2240 agreement=2240
phase=held total=2240 sync=2240 moira=2240 raw=2240 hook=2240 post=2240 mask_rule=2240 edge_rule=2240 agreement=2240
phase=rearm total=2240 sync=2240 moira=2240 raw=0 hook=2240 post=2240 mask_rule=0 edge_rule=2240 agreement=2240
"""
IRQ="\n".join(sorted(REG_IRQ));TRACE="\n".join(sorted(REG_TRACE));MOVE="unique=8192 moira=8192 musashi=8192"
class Qualification(unittest.TestCase):
    def check(self,off=OFF,on=ON,irq=IRQ,trace=TRACE,move=MOVE):return qualify(off,on,irq,trace,move)
    def test_paired(self):
        r=self.check();self.assertEqual((r["unique_scenarios"],r["baseline_qualified_states"],r["candidate_qualified_states"]),(2240,2240,6720))
        self.assertEqual((r["baseline_mask_rule"],r["candidate_edge_rule"]),(4032,6720))
        self.assertFalse(r["training"])
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.check(on=ON+ON.splitlines()[1])
    def test_wrong_ack(self):
        with self.assertRaises(ValueError):self.check(on=ON.replace("ack_good=2240","ack_good=2239"))
    def test_missing_phase(self):
        with self.assertRaises(ValueError):self.check(on="\n".join(ON.splitlines()[:-1]))
    def test_not_baseline(self):
        with self.assertRaises(ValueError):self.check(off=ON)
    def test_held_regression(self):
        with self.assertRaises(ValueError):self.check(on=ON.replace("raw=2240","raw=0"))
    def test_rearm_sync(self):
        with self.assertRaises(ValueError):self.check(on=ON.replace("sync=2240","sync=2239"))
    def test_wrong_rule(self):
        with self.assertRaises(ValueError):self.check(on=ON.replace("edge_rule=2240","edge_rule=2239"))
    def test_diagnostic(self):
        with self.assertRaises(ValueError):self.check(on=ON+"difference phase=held sync=1")
    def test_irq_regression(self):
        with self.assertRaises(ValueError):self.check(irq=IRQ.replace("candidate=1344","candidate=1343"))
    def test_trace_regression(self):
        with self.assertRaises(ValueError):self.check(trace=TRACE.replace("agreement=512","agreement=511"))
    def test_move_regression(self):
        with self.assertRaises(ValueError):self.check(move=MOVE.replace("musashi=8192","musashi=8191"))
if __name__=="__main__":unittest.main()
