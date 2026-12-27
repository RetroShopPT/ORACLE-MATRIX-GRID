"""Synthetic proof and boundary tests for pending-window verification."""
import json
import unittest
from unittest.mock import patch

import pending_chain as c
from bench_pending_chain import HOURS, METRICS, encode, fixture, sha, variants


def check(records, **kw):
    args=dict(first_hour=HOURS[0],last_hour=HOURS[-1],first_sha256=sha(records[0]),
              tip_sha256=sha(records[-1]),required_metrics=METRICS)
    args.update(kw)
    return c.verify_pending_window(records,**args)


def relink(records):
    # Simulate a producer recomputing hashes of malformed records.
    for i in range(1,len(records)):
        obj=json.loads(records[i])
        obj["previous_pending"]["sha256"]=sha(records[i-1])
        records[i]=encode(obj)


class PendingChainTests(unittest.TestCase):
    def test_valid_contiguous_window_crosses_midnight(self):
        r=check(fixture())
        self.assertEqual(r["pending_receipts"],16)
        self.assertEqual(r["immediate_links_verified"],15)
        self.assertEqual(r["null_metric_slots_verified"],48)
        self.assertEqual(r["observed_hours_proven"],0)
        self.assertFalse(r["source_reconstruction_proven"])
        self.assertEqual(r["last_hour"],"2000-01-02T08")

    def test_all_63_history_mutations_rejected_with_fixed_pins(self):
        records=fixture()
        for kind,bad in variants(records):
            with self.subTest(kind=kind):
                with self.assertRaises(c.PendingChainError):
                    check(bad,first_sha256=sha(records[0]),tip_sha256=sha(records[-1]))

    def test_relinked_wrong_declared_hour_rejected(self):
        records=fixture()
        obj=json.loads(records[5]); obj["closed_hour_utc"]=HOURS[4]
        records[5]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^hour_mismatch$"):
            check(records)

    def test_relinked_non_null_zero_is_not_unknown(self):
        records=fixture()
        obj=json.loads(records[6]); obj["closed_hour_metrics"]["jobs"]=0
        records[6]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^unobserved_metric_not_null$"):
            check(records)

    def test_missing_metric_contract_rejected(self):
        records=fixture()
        obj=json.loads(records[1]); del obj["closed_hour_metrics"]["jobs"]
        records[1]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^metric_contract_mismatch$"):
            check(records)

    def test_legacy_anchor_only_under_explicit_option(self):
        records=fixture()
        records[0]=encode({"hour17_observed":False,"hour17_reconstruction_pending":True})
        relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^invalid_schema$"):
            check(records)
        r=check(records,allow_legacy_anchor=True)
        self.assertEqual(r["legacy_anchors_without_metric_contract"],1)
        self.assertEqual(r["null_metric_slots_verified"],45)
        # Later legacy record cannot use anchor exception.
        obj=json.loads(records[1]); del obj["schema"]; del obj["closed_hour_utc"]; del obj["closed_hour_metrics"]
        records[1]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^invalid_schema$"):
            check(records,allow_legacy_anchor=True)

    def test_missing_declared_link_hour_explicit_and_never_waives_hash(self):
        records=fixture()
        obj=json.loads(records[5]); del obj["previous_pending"]["closed_hour_utc"]
        records[5]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^previous_hour_mismatch$"):
            check(records)
        self.assertEqual(check(records,allow_missing_link_hour=True)["links_without_declared_hour"],1)
        obj=json.loads(records[5]); obj["previous_pending"]["sha256"]="0"*64
        records[5]=encode(obj)
        # Preserve corrupt link, relink only later links.
        tail=records[5:]; relink(tail); records[5:]=tail
        with self.assertRaisesRegex(c.PendingChainError,"^previous_digest_mismatch$"):
            check(records,allow_missing_link_hour=True)

    def test_bad_marker_even_if_relinked(self):
        records=fixture()
        obj=json.loads(records[2]); obj["hour"+HOURS[2][-2:]+"_observed"]=True
        records[2]=encode(obj); relink(records)
        with self.assertRaisesRegex(c.PendingChainError,"^not_explicitly_pending$"):
            check(records)

    def test_duplicate_keys_and_nonfinite_rejected(self):
        for suffix,category in [(b',"schema":1}',"duplicate_json_key"),
                                (b',"foo":1e999}',"nonfinite_json")]:
            records=fixture()
            records[-1]=records[-1][:-1]+suffix
            with self.assertRaisesRegex(c.PendingChainError,"^"+category+"$"):
                check(records)

    def test_bounds_and_types(self):
        records=fixture()
        for args in ({"first_hour":"2000-02-31T00"},{"last_hour":"2000-01-02T00"},
                     {"first_sha256":"a"*63},{"allow_legacy_anchor":1},
                     {"required_metrics":("jobs","jobs")},{"required_metrics":()}):
            with self.subTest(args=args), self.assertRaises(c.PendingChainError):
                check(records,**args)
        with patch.object(c,"_MAX_RECEIPT_BYTES",10):
            with self.assertRaisesRegex(c.PendingChainError,"^receipt_byte_limit$"):
                check(records)
        with patch.object(c,"_MAX_TOTAL_BYTES",10):
            with self.assertRaisesRegex(c.PendingChainError,"^total_byte_limit$"):
                check(records)

    def test_path_and_nested_chain_are_not_followed(self):
        records=fixture()
        obj=json.loads(records[-1])
        obj["previous_pending"]["path"]="../not-read.json"
        obj["previous_pending"]["chain"]={"arbitrary":"not authoritative"}
        records[-1]=encode(obj)
        with patch("builtins.open",side_effect=AssertionError("unexpected filesystem read")):
            r=check(records)
        self.assertEqual(r["immediate_links_verified"],15)


if __name__=="__main__":
    unittest.main()
