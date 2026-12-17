import unittest
from unittest.mock import patch
from pathlib import Path
from advanced_curriculum import GROUPS,rows,check,digest
from mlx_specialists import score
from advanced_router import choose
from federated_rag import federate
class AdvancedTest(unittest.TestCase):
    def test_splits(self):
        for group in GROUPS:
            tr,ho=rows(group)
            self.assertFalse({x["prompt"] for x in tr}&{x["prompt"] for x in ho})
            self.assertEqual({x["family"] for x in tr},set(GROUPS[group]))
            self.assertEqual(len(digest(tr,ho)),64)
    def test_strict_check(self):
        self.assertTrue(check("A.","A"))
        self.assertFalse(check("A because ...","A"))
        self.assertFalse(check("print(255)","255"))
    def test_gate(self):
        hold=[{"family":"Swift","kind":"trace","answer":"1"},{"family":"Swift","kind":"trace","answer":"2"}]
        raw={"base":["1","0"],"candidate":["0","2"],"initial_loss":2,"final_loss":1,"heldout_initial_loss":2,"heldout_final_loss":1}
        self.assertEqual(score(raw,hold)["status"],"candidate_rejected")
        raw["candidate"]=["1","2"]
        self.assertEqual(score(raw,hold)["status"],"candidate_review_required")
        self.assertFalse(score(raw,hold)["promoted"])
    def test_route(self):
        for privacy in ("private","local_only"):
            self.assertEqual(choose("Metal",privacy,"code",False,{})["route"],"defer_local")
        self.assertEqual(choose("Metal","public","code",False,{})["route"],"reviewed_external_handoff")
        self.assertFalse(choose("Swift","public","code",True,{})["automatic_spend"])
        self.assertEqual(choose("NEON","private","exact",False,{})["route"],"deterministic_local")
    def test_scope_and_stale(self):
        with self.assertRaises(ValueError):federate([("a","x"),("a","y")],"q")
        with patch("federated_rag.project_checkout",return_value=(Path("/tmp"),"repo")),patch("federated_rag.head",return_value="new"),patch("federated_rag.index_commit",return_value="old"),patch("federated_rag.retrieve") as retrieve:
            r=federate([("a","x")],"q");self.assertEqual(r["status"],"insufficient_evidence");retrieve.assert_not_called()
    def test_federated_refs(self):
        result={"evidence":[{"id":"E1","commit":"ok","excerpt":"data","methods":["lexical"]}],"semantic_status":"not_requested"}
        with patch("federated_rag.project_checkout",return_value=(Path("/tmp"),"repo")),patch("federated_rag.head",return_value="ok"),patch("federated_rag.index_commit",return_value="ok"),patch("federated_rag.retrieve",return_value=result):
            r=federate([("a","x"),("b","y")],"q");self.assertEqual([x["id"] for x in r["evidence"]],["E1","E2"]);self.assertFalse(r["automatic_external_transfer"])
