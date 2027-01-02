import unittest
from signed_displacement import prompt
from structured_steps import encode
from candidate_training import operands,paired,summarize

class CandidateMetrics(unittest.TestCase):
    def test_scope_and_operands(self):
        self.assertEqual(operands(prompt(0,255)),(0,255))
        with self.assertRaises(ValueError):operands("DBcc")
    def test_paired_field_and_final(self):
        rows=[{"prompt":prompt(0,255)},{"prompt":prompt(16777215,1)}]
        exact=[encode(0,255),encode(16777215,1)]
        out={"baseline":["255,255,-1,16777215",exact[1]],"candidate":[exact[0],"0,0,0,0"]}
        r=paired(rows,out)
        self.assertEqual(r["baseline"]["final_correct"],2)
        self.assertEqual(r["baseline"]["trace_correct"],1)
        self.assertEqual(r["candidate"]["final_correct"],2)
        self.assertEqual(r["candidate"]["trace_correct"],1)
        self.assertEqual(r["gains"],{"trace_correct":1,"final_correct":0})
        self.assertEqual(r["regressions"],{"trace_correct":1,"final_correct":0})
    def test_unaligned_and_malformed(self):
        rows=[{"prompt":prompt(0,255)}]
        with self.assertRaises(ValueError):summarize(rows,[])
        result,_=summarize(rows,["255,255"])
        self.assertEqual(result["format_ok"],0)
        self.assertEqual(result["trace_correct"],0)

if __name__=="__main__":unittest.main()
