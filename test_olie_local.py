import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from olie_local import rational,extract,foundation_generate
class LocalIntelligenceTests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(rational("(1/3+2/3)*7")["exact"],"7")
        self.assertEqual(rational("-1/4")["exact"],"-1/4")
    def test_reject(self):
        for x in ("2**3","__import__('os')","1/0","1.5+2","[1]"):
            with self.assertRaises((ValueError,SyntaxError)):rational(x)
    def test_evidence(self):
        rows=[{"path":"README.md","commit_id":"sha","excerpt":"resource scheduling requires a lock"},{"path":"OTHER.md","commit_id":"sha","excerpt":"unrelated"}]
        out=extract("resource scheduling",rows)
        self.assertEqual(len(out["evidence"]),1);self.assertFalse(out["generation_performed"])
        self.assertEqual(extract("absent",rows)["status"],"insufficient_evidence")
    def test_foundation_gate(self):
        with tempfile.TemporaryDirectory() as tmp, patch("olie_local.STATE",Path(tmp)), patch("olie.guardian",return_value={"allowed":False,"reasons":["fixture"]}):
            self.assertFalse(foundation_generate("test",4)["generation_performed"])
    def test_route(self):
        from olie_intelligence import plan_route
        self.assertEqual(plan_route("exact_arithmetic","local_only",False,False,False,False,False)["route"],"local_exact_rational")
        self.assertEqual(plan_route("generation","local_only",True,True,False,False,False,True)["route"],"local_foundation_candidate")
        self.assertEqual(plan_route("generation","local_only",False,False,False,False,False,True)["route"],"defer_or_local_manual")
