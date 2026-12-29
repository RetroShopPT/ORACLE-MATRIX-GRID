"""Read-only integration tests on the independent synthetic replay fixture."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_hourly_batch_replay import fixture, digest, START, ONE
from hourly_prefix_readback import inspect_batch_prefix, Conflict
from hourly_pending_prefix import PendingEvidenceError, remaining_pending_hours
from publish_once import publish_json_once, encode
import hourly_prefix_readback as module
import hourly_batch_replay as batch


def window(n=6):
    return [(START + i * ONE).strftime("%Y-%m-%dT%H") for i in range(n)]


def naive_hour_only(root, plan, hours, receipt_claims):
    """Diagnostic baseline: verifies hour bytes, not their prerequisites.

    Not an existing production driver. It illustrates the missing proof
    if PR77 is supplied with matching hour files alone.
    """
    planned = {h: digest(obj) for h, obj in zip(hours, plan["hours"])}
    readbacks = {}
    for (h, obj) in zip(hours, plan["hours"]):
        p = root / "hourly-comparison" / (h+".json")
        if p.exists():
            if p.read_bytes() != encode(obj):
                raise Conflict("artifact_conflict")
            readbacks[h] = digest(obj)
    return remaining_pending_hours(hours, planned, readbacks, receipt_claims)


def snapshot(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_ino, p.stat().st_mtime_ns)
            for p in root.rglob("*") if p.is_file()}


class ReadbackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/"r"
        self.path, self.plan, self.prior, self.entries, self.anchor = fixture(self.root)
        self.hours = window()

    def inspect(self, claims=None, **kw):
        return inspect_batch_prefix(self.root, self.path, kw.pop("hours",self.hours),
            expected_plan_sha256=kw.pop("plan_pin",digest(self.plan)),
            expected_prior_sha256=kw.pop("prior_pin",self.prior),
            receipt_claims={} if claims is None else claims, **kw)

    def publish(self, ids):
        for i in ids:
            p,obj=self.entries[i]
            publish_json_once(p,obj)

    def test_exact_prefix_all_64_presence_masks(self):
        valid = rejected = 0
        for mask in range(64):
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)/"r";p,plan,prior,entries,_=fixture(root)
                for i,(path,obj) in enumerate(entries):
                    if mask & (1<<i):publish_json_once(path,obj)
                before=snapshot(root)
                kwargs=dict(expected_plan_sha256=digest(plan),expected_prior_sha256=prior,receipt_claims={})
                n=mask.bit_count()
                if mask==(1<<n)-1:
                    v=inspect_batch_prefix(root,p,self.hours,**kwargs)
                    self.assertEqual(v["prefix_artifacts"],n)
                    self.assertEqual(v["pending_hours"],self.hours[max(n-2,0):])
                    valid+=1
                else:
                    with self.assertRaises(Conflict):inspect_batch_prefix(root,p,self.hours,**kwargs)
                    rejected+=1
                self.assertEqual(before,snapshot(root))
        self.assertEqual((valid,rejected),(7,57))

    def test_feedback_and_audit_required_even_with_matching_hour(self):
        self.publish([2])
        self.assertEqual(naive_hour_only(self.root,self.plan,self.hours,{}),self.hours[1:])
        before=snapshot(self.root)
        with self.assertRaisesRegex(Conflict,"noncontiguous_prefix"):self.inspect()
        self.assertEqual(before,snapshot(self.root))

    def test_crash_after_hour_before_receipt(self):
        self.publish(range(3))
        v=self.inspect()
        self.assertEqual(v["pending_hours"],self.hours[1:])
        self.assertEqual(v["verified_readbacks"],{self.hours[0]:digest(self.plan["hours"][0])})
        self.assertEqual(v,self.inspect())
        # Existing replay completes independently; read-only cursor never writes.
        out=batch.resume_batch(self.root,self.path,expected_plan_sha256=digest(self.plan),
                               expected_prior_sha256=self.prior)
        self.assertTrue(out["verified"])
        self.assertEqual(self.inspect()["pending_hours"],self.hours[4:])

    def test_claim_cannot_advance_without_readback(self):
        self.publish(range(2))
        with self.assertRaises(PendingEvidenceError):
            self.inspect({self.hours[0]:digest(self.plan["hours"][0])})

    def test_conflicting_prerequisite_even_if_hour_matches(self):
        p,_=self.entries[0];publish_json_once(p,{"wrong":True})
        self.publish([1,2])
        before=snapshot(self.root)
        with self.assertRaisesRegex(Conflict,"artifact_conflict"):self.inspect()
        self.assertEqual(before,snapshot(self.root))

    def test_plan_and_anchor_pins_and_window(self):
        with self.assertRaisesRegex(Conflict,"plan_pin_mismatch"):self.inspect(plan_pin="0"*64)
        with self.assertRaisesRegex(Conflict,"prior_checkpoint_mismatch"):self.inspect(prior_pin="0"*64)
        with self.assertRaises(PendingEvidenceError):self.inspect(hours=self.hours[1:])
        self.assertFalse(any(p.exists() for p,_ in self.entries))

    def test_guard_during_second_pass_refuses_not_readback(self):
        self.publish(range(3))
        before=snapshot(self.root)
        reads=0;real=module._read
        def read(*a):
            nonlocal reads
            reads+=1
            return real(*a)
        def guard():
            if reads>=8:raise RuntimeError("private reason")
        with patch.object(module,"_read",side_effect=read):
            with self.assertRaisesRegex(Conflict,"^guard_stopped$"):self.inspect(guard=guard)
        self.assertEqual(before,snapshot(self.root))

    def test_mutated_suffix_between_passes_rejected(self):
        self.publish(range(3))
        real=module._read
        calls=0
        target,obj=self.entries[3]
        def read(p,*a):
            nonlocal calls
            if p==target:
                calls+=1
                if calls==2:publish_json_once(target,obj)
            return real(p,*a)
        with patch.object(module,"_read",side_effect=read):
            with self.assertRaisesRegex(Conflict,"prefix_changed"):self.inspect()

    def test_links_rejected(self):
        p,_=self.entries[0]
        try:p.symlink_to(self.path)
        except OSError:self.skipTest("symlink unavailable")
        with self.assertRaises(Conflict):self.inspect()
        self.assertTrue(p.is_symlink())


if __name__=="__main__":
    unittest.main()
