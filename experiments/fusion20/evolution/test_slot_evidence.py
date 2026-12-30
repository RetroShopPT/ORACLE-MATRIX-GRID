"""Cross-checks on original synthetic metadata, including interruptions."""
from copy import deepcopy
from itertools import product
import json
import random
import unittest

from bench_slot_evidence import fixture, scan
from lease_health import summarize
from slot_evidence import reconcile


class EvidenceTests(unittest.TestCase):
    def test_single_slot_product(self):
        for state, reports, deferred, cycle in product(
                ("absent", "pass", "TimeoutError", "other"), range(3), range(2), range(2)):
            doc = fixture(1)
            if cycle:
                doc["records"] = [dict(slot=100, record_slot=100, observed_at=30000,
                                       interval_seconds=300, status="deferred",
                                       reason="lock_unavailable", audit_present=False,
                                       training=False, promoted=False)]
            if state == "pass":
                doc["nats"] = [dict(slot=100, status=state)]
            elif state != "absent":
                doc["nats"] = [dict(slot=100, status="failed", error=state)]
            doc["reports"] = [dict(report_id=n+1, optimizer_updates=40,
                                   observed_at=30000) for n in range(reports)]
            doc["deferrals"] = [dict(status="resource_deferred", observed_at=30299)]*deferred
            actual = reconcile(**doc)
            self.assertEqual(actual, scan(**doc))
            self.assertEqual(actual["observations"]["reports"], reports)
            self.assertIs(actual["coordinator"]["model_evaluation_proven"], False)

    def test_permutation_and_regressions(self):
        rng = random.Random(3012)
        for size in (1, 2, 12, 31, 288):
            doc = fixture(size)
            expected = scan(**doc)
            for key in ("reports", "deferrals", "nats", "records"):
                rng.shuffle(doc[key])
            before = deepcopy(doc)
            result = reconcile(**doc)
            self.assertEqual(doc, before)
            self.assertEqual(result, expected)
            self.assertEqual(result["coordinator"],
                             summarize(doc["start"], doc["end"], doc["records"]))

    def test_replay_and_conflict(self):
        doc = fixture(12)
        expected = reconcile(**doc)
        for key in ("reports", "deferrals"):
            doc[key] += deepcopy(doc[key])
        self.assertEqual(reconcile(**doc), expected)
        for field in ("observed_at", "optimizer_updates"):
            bad = deepcopy(doc)
            bad["reports"][-1][field] += 1
            with self.assertRaises(ValueError):
                reconcile(**bad)
        doc["nats"].append(doc["nats"][0])
        with self.assertRaises(ValueError):
            reconcile(**doc)

    def test_boundaries(self):
        doc = fixture(2)
        doc["reports"] = [dict(report_id=i+1, optimizer_updates=2, observed_at=t)
                          for i,t in enumerate((30000, 30299, 30300, 30599))]
        result = reconcile(**doc)["observations"]
        self.assertEqual(result["reports_in_timeouts"], 2)
        self.assertEqual(result["reports_without_cycle"], 2)
        self.assertEqual(result["updates_in_timeouts"], 4)
        for source in ("reports", "deferrals"):
            for t in (29999, 30600, True, 30000.0, None):
                invalid = deepcopy(doc)
                invalid[source][0]["observed_at"] = t
                with self.assertRaises(ValueError):
                    reconcile(**invalid)

    def test_invalid_or_private_fields(self):
        for key, fields in (("reports", ("report_id", "optimizer_updates")),
                            ("nats", ("slot", "status", "error")),
                            ("deferrals", ("status",))):
            for field in (*fields, "extra"):
                for value in (True, 0, -1, 2**63, 1.0, None, "untrusted detail"):
                    doc = fixture(3)
                    doc[key][0][field] = value
                    with self.assertRaises(ValueError) as error:
                        reconcile(**doc)
                    self.assertNotIn("untrusted detail", str(error.exception))
        self.assertNotIn("report_id", json.dumps(reconcile(**fixture(3))))

    def test_no_evidence(self):
        result = reconcile(**fixture(1))
        self.assertFalse(result["coordinator"]["evidence_complete"])
        self.assertEqual(result["observations"]["missing_slots"], 1)
        self.assertEqual(result["observations"]["reports"], 0)

    def test_invalid_sources(self):
        for key in ("reports", "nats", "deferrals"):
            for value in (None, {}, [None], [1]*130000):
                doc = fixture(2)
                doc[key] = value
                with self.assertRaises(ValueError):
                    reconcile(**doc)
