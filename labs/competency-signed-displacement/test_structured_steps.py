import json
import subprocess
import sys
import unittest
from pathlib import Path
from structured_steps import FIELDS, encode, score, example, SYSTEM
from signed_displacement import steps, key, prompt

ROOT = Path(__file__).parent
PCS = (0,1,127,128,255,2**24-129,2**24-1,2**32-1)
CASES = [(pc,b+256*7) for pc in PCS for b in range(256)]

class Structured(unittest.TestCase):
    def test_reference(self):
        ref = ROOT / ("reference_steps.exe" if sys.platform=="win32" else "reference_steps")
        got = subprocess.check_output([str(ref.resolve())], input="".join(f"{p} {e}\n" for p,e in CASES).encode(), timeout=12).decode().splitlines()
        self.assertEqual(got, [encode(p,e) for p,e in CASES])
        self.assertEqual(sum(score(p,e,r)["trace_correct"] for (p,e),r in zip(CASES,got)),2048)

    def test_independent_mutations(self):
        misses_final_only=identified=0
        for pc,encoded in CASES:
            good=encode(pc,encoded).split(",")
            for idx,field in enumerate(FIELDS):
                bad=good.copy()
                bad[idx]=str(int(bad[idx])+1)
                res=score(pc,encoded,",".join(bad))
                self.assertTrue(res["format_ok"])
                self.assertFalse(res["trace_correct"])
                self.assertEqual(res["first_wrong_field"],field)
                self.assertEqual(sum(res["field_correct"].values()),3)
                # Same synthetic response, evaluated by final-answer projection.
                misses_final_only += res["final_correct"]
                identified += res["first_wrong_field"] == field
        self.assertEqual(misses_final_only,6144)
        self.assertEqual(identified,8192)
        print(json.dumps({"synthetic_single_field_corruptions":8192,"final_only_misses":misses_final_only,"structured_localized":identified}),flush=True)

    def test_compensating_errors(self):
        r=score(0,255,"255,255,-1,16777215")
        self.assertTrue(r["final_correct"])
        self.assertFalse(r["trace_correct"])
        self.assertEqual(r["first_wrong_field"],"signed_displacement")

    def test_format_fail_closed(self):
        for response in ("255,-1,-1", "255,-1,-1,16777215,0", "255,-1,-1,16777215\n0", "255,-1,-1,1e7", "255,-1,-1,True", "255,-1,-1,016777215", "", None, "1"*129):
            r=score(0,255,response)
            self.assertFalse(r["format_ok"])
            self.assertFalse(r["trace_correct"])
            self.assertFalse(r["final_correct"])
            self.assertIsNone(r["first_wrong_field"])

    def test_exact_conversation_and_key(self):
        e=example(2**24,511)
        self.assertEqual(e["messages"][0]["content"],SYSTEM)
        self.assertEqual(e["messages"][1]["content"],prompt(2**24,511))
        self.assertEqual(e["operand_key"],list(key(prompt(0,255))))
        self.assertTrue(score(2**24,511,e["messages"][2]["content"])["trace_correct"])

if __name__=="__main__":
    unittest.main()
