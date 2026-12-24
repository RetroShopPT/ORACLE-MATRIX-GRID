"""Synthetic regressions for a per-comparison frozen-suite manifest."""
import copy
import unittest
from unittest.mock import patch

import compare_reports as comparator
from test_comparison_contract import fixture, TEST_PIN

class SharedCoverageTests(unittest.TestCase):
    def test_one_regeneration_and_pin_per_comparison(self):
        a,b=fixture()
        with patch.object(comparator,"cases",wraps=comparator.cases) as cases, \
             patch.object(comparator,"fingerprint",wraps=comparator.fingerprint) as fingerprint:
            result=comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
            self.assertTrue(result["frozen_coverage_verified"])
            self.assertEqual((cases.call_count,fingerprint.call_count),(1,1))
            self.assertEqual(comparator.compare(a,b,expected_suite_sha256=TEST_PIN),result)
            self.assertEqual((cases.call_count,fingerprint.call_count),(2,2))
    def test_both_report_seeds_strict(self):
        for side in (0,1):
            for seed in (True,1.0,None,2):
                a,b=fixture()
                (a,b)[side]["seed"]=seed
                with self.subTest(side=side,seed=seed),self.assertRaises(ValueError):
                    comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
    def test_second_report_coverage_not_bypassed(self):
        for side in (0,1):
            for change in (lambda r:r["rows"][0].update(domain="alien"),
                           lambda r:r["rows"][0].update(id="alien-00"),
                           lambda r:r["rows"][0].update(id=r["rows"][1]["id"]),
                           lambda r:r.update(correct=4),
                           lambda r:r.update(suite_sha256="b"*64)):
                a,b=fixture()
                change((a,b)[side])
                with self.subTest(side=side),self.assertRaises(ValueError):
                    comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
    def test_wrong_external_pin_and_no_global_cache(self):
        a,b=fixture()
        comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
        with self.assertRaises(ValueError):
            comparator.compare(a,b,expected_suite_sha256="a"*64)
        # Changing the generator must force revalidation, not reuse prior evidence.
        with patch.object(comparator,"cases",return_value=[]):
            with self.assertRaises(ValueError):
                comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
        self.assertTrue(comparator.validate_coverage(a,TEST_PIN)["cases"]==24)
    def test_input_unchanged(self):
        a,b=fixture();snapshot=copy.deepcopy((a,b))
        comparator.compare(a,b,expected_suite_sha256=TEST_PIN)
        self.assertEqual((a,b),snapshot)
if __name__=="__main__":
    unittest.main()
