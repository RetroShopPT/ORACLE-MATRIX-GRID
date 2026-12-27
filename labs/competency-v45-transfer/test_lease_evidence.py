import errno
import json
import unittest
from contextlib import contextmanager
import preflight as candidate
from bench_lease_evidence import CASES, invoke, fixture, baseline

class LeaseEvidenceTests(unittest.TestCase):
    def test_exact_available_code_and_ambiguous_errno(self):
        for n,w,c in CASES:
            with self.subTest(n=n,w=w):
                old=invoke(baseline,n,w)
                new=invoke(candidate,n,w)
                self.assertEqual(old,(n,))
                self.assertEqual(new,(n,w,c))

    def test_no_owner_or_retry_inference(self):
        for n,w,_ in CASES:
            ev=candidate.lease_error_evidence(fixture(n,w))
            self.assertIs(ev["lock_owner_proven"],False)
            self.assertIs(ev["retry_authorized"],False)
            self.assertNotIn("synthetic-private-marker",json.dumps(ev))

    def test_no_string_or_bool_codes(self):
        for v in ("synthetic-private-marker",True,-1,2**32,1.5,{}):
            e=OSError("private")
            e.errno=v;e.winerror=v
            er=candidate.LeaseUnavailable("worker",e)
            self.assertIsNone(er.errno)
            self.assertIsNone(er.evidence["winerror"])
            self.assertEqual(str(er),"lease_unavailable:worker:None")

    def test_distinct_codes_not_same_cause(self):
        self.assertEqual(len({invoke(baseline,n,w) for n,w,_ in CASES[:4]}),1)
        self.assertEqual(len({invoke(candidate,n,w) for n,w,_ in CASES[:4]}),4)

    def test_second_failure_unwinds_without_retry(self):
        events=[]
        @contextmanager
        def factory(p):
            events.append(("enter",p))
            if p=="b":raise fixture(errno.EACCES,32)
            try:yield
            finally:events.append(("exit",p))
        with self.assertRaises(candidate.LeaseUnavailable) as ctx:
            with candidate.labeled_leases([("worker","a"),("coordinator","b")],factory):
                self.fail("body reached")
        self.assertEqual(events,[("enter","a"),("enter","b"),("exit","a")])
        self.assertEqual(ctx.exception.label,"coordinator")
        self.assertEqual(ctx.exception.evidence["category"],"windows_sharing_violation")

    def test_body_and_release_errors_not_entry_failures(self):
        @contextmanager
        def factory(p):
            try:yield
            finally:
                if p=="release":raise fixture(errno.EACCES,33)
        for phase in ("body","release"):
            with self.assertRaises(OSError) as ctx:
                with candidate.labeled_leases([("worker",phase)],factory):
                    if phase=="body":raise fixture(errno.EACCES,5)
            self.assertNotIsInstance(ctx.exception,candidate.LeaseUnavailable)

    def test_reject_non_os_exception(self):
        with self.assertRaises(TypeError):
            candidate.lease_error_evidence(ValueError("private"))

if __name__=="__main__": unittest.main()
