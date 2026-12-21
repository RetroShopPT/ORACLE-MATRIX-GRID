import unittest
from curriculum import flags,compare,parse_answer
from output_diagnostics import diagnose
from patch_worker import candidate,IMPORT,EVAL,REPORT

class Tests(unittest.TestCase):
    def test_categories(self):
        rows=[{"answer":"42"}]*8
        outputs=["42","Answer: 42.","43","","0x2a","Answer: 41.","42 or 43",None]
        score=flags(rows,outputs)
        counts=diagnose(rows,outputs,score,parse_answer)
        self.assertEqual(list(counts.values()),[1,1,2,1,1,1,1])
        self.assertEqual(sum(counts.values()),8)
        self.assertEqual(sum(score["semantic"]),2)
        self.assertEqual(sum(score["exact"]),1)
    def test_preserve_scores(self):
        rows=[{"answer":"42"}]*3
        b=flags(rows,["0x2a","","41"]);a=flags(rows,["42","42","41"])
        def both(x):return dict(validation=dict(x),test=dict(x))
        original=compare(both(b),both(a))
        for row,outs in ((b,["0x2a","","41"]),(a,["42","42","41"])):
            row["output_diagnostics"]=diagnose(rows,outs,row,parse_answer)
        self.assertEqual(original,compare(both(b),both(a)))
        self.assertTrue(original["accepted_experimental"])
        self.assertFalse(original["promoted"])
    def test_count(self):
        with self.assertRaises(ValueError):
            diagnose([],["42"],{"exact":[],"semantic":[]},parse_answer)
    def test_worker_drift(self):
        with self.assertRaises(ValueError):
            candidate("print('different')")
    def test_no_raw_output(self):
        rows=[{"answer":"1"}];outputs=["private synthetic placeholder"]
        counts=diagnose(rows,outputs,flags(rows,outputs),parse_answer)
        self.assertNotIn(outputs[0],repr(counts))
        self.assertEqual(counts["other_format"],1)

if __name__=="__main__":
    unittest.main()
