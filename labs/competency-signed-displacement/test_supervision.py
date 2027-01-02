import unittest
from supervision import assistant_labels,pad_training_batch,paired_transitions

class Supervision(unittest.TestCase):
    def test_mask_prefix(self):
        self.assertEqual(assistant_labels([1,2],[1,2,7,8]),([1,2,7,8],[-100,-100,7,8]))
    def test_reject_mismatch_and_empty_target(self):
        for prefix,full in [([1],[2,3]),([1],[1]),([1,2],[1])]:
            with self.assertRaises(ValueError):assistant_labels(prefix,full)
    def test_no_truncation(self):
        with self.assertRaises(ValueError):assistant_labels([1],[1]+[2]*33)
        with self.assertRaises(ValueError):assistant_labels([1]*256,[1]*256+[2])
    def test_padding_is_not_supervised(self):
        self.assertEqual(pad_training_batch([([1,2],[-100,2]),([1,3,4],[-100,3,4])],0),
            ([[1,2,0],[1,3,4]],[[1,1,0],[1,1,1]],[[-100,2,-100],[-100,3,4]]))
    def test_reject_bad_batch(self):
        for batch in ([],[([1],[])]):
            with self.assertRaises(ValueError):pad_training_batch(batch,0)
    def test_paired_transitions(self):
        a=[dict(trace_correct=False,final_correct=True),dict(trace_correct=True,final_correct=True)]
        b=[dict(trace_correct=True,final_correct=True),dict(trace_correct=False,final_correct=False)]
        self.assertEqual(paired_transitions(a,b),{"gains":{"trace_correct":1,"final_correct":0},"regressions":{"trace_correct":1,"final_correct":1}})
        with self.assertRaises(ValueError):paired_transitions(a,b[:1])
if __name__=="__main__":unittest.main()
