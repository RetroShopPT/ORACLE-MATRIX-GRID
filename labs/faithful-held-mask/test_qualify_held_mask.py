import unittest
from qualify_held_mask import compare, verify

OFF = """total=3584 sync=3584 moira=3584 raw=0 qualified=448 edge_only=448 edge_or_level=3584 ack_enabled=0 ack_good=0
lower=3136 moira=3136 musashi=0 unchanged=448 moira_control=448 musashi_control=448
"""
ON = """total=3584 sync=3584 moira=3584 raw=3136 qualified=3584 edge_only=448 edge_or_level=3584 ack_enabled=1 ack_good=3584
lower=3136 moira=3136 musashi=3136 unchanged=448 moira_control=448 musashi_control=448
"""

class QualifyTests(unittest.TestCase):
    def test_comparison(self):
        r=compare(OFF,ON,0,0)
        self.assertEqual(r["gained_reference_matches"],3136)
        self.assertFalse(r["runtime_corrected"] or r["model_weight_gain"])
    def test_mode_swap(self):
        with self.assertRaises(ValueError): verify(OFF,1,0)
    def test_nonzero(self):
        with self.assertRaises(ValueError): verify(ON,1,2)
    def test_missing(self):
        with self.assertRaises(ValueError): verify(ON.splitlines()[0],1,0)
    def test_duplicate(self):
        with self.assertRaises(ValueError): verify(ON+ON,1,0)
    def test_bad_sync(self):
        with self.assertRaises(ValueError): verify(ON.replace("sync=3584","sync=3583"),1,0)
    def test_bad_ack(self):
        with self.assertRaises(ValueError): verify(ON.replace("ack_good=3584","ack_good=3583"),1,0)
    def test_control(self):
        with self.assertRaises(ValueError): verify(ON.replace("musashi_control=448","musashi_control=447"),1,0)
    def test_bad_lower(self):
        with self.assertRaises(ValueError): verify(ON.replace("musashi=3136","musashi=3135"),1,0)
    def test_bad_prediction(self):
        with self.assertRaises(ValueError): verify(ON.replace("edge_or_level=3584","edge_or_level=448"),1,0)
    def test_false_mode(self):
        with self.assertRaises(ValueError): verify(ON,True,0)
    def test_extra_field(self):
        with self.assertRaises(ValueError): verify(ON.replace("ack_good=3584","ack_good=3584 extra=1"),1,0)
if __name__=="__main__": unittest.main()
