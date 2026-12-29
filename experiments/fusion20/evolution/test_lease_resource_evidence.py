import os
from pathlib import Path
import tempfile
import unittest
from lease_resource_evidence import ResourceUser, summarize, collect, MAX_USERS

class EvidenceTests(unittest.TestCase):
    def result(self, users, code=0, a=(1,), b=(1,), check=lambda _:True):
        r=summarize(a,b,code=code,users=users,check_identity=check)
        self.assertIs(r["owner_proven"],False)
        self.assertIsNone(r["lease_available"])
        return r
    def test_empty_never_available(self):
        self.assertEqual(self.result([])["status"],"no_users_reported")
    def test_known_identity_only_evidence(self):
        r=self.result([ResourceUser(123,456)])
        self.assertEqual((r["status"],r["verified_users"]),("resource_users_observed",1))
    def test_recycled_pid(self):
        r=self.result([ResourceUser(123,456)],check=lambda _:False)
        self.assertEqual(r["status"],"reported_identities_unverified")
    def test_denied_identity(self):
        def denied(_):raise PermissionError()
        self.assertEqual(self.result([ResourceUser(1,2)],check=denied)["identity_unverified"],1)
    def test_race(self):
        self.assertEqual(self.result([ResourceUser(1,2)],b=(2,))["status"],"missing_or_changed")
    def test_api_error(self):
        self.assertEqual(self.result([ResourceUser(1,2)],code=5)["status"],"api_unavailable")
    def test_bad_lists(self):
        for xs in ([ResourceUser(True,2)],[ResourceUser(1,0)],
                   [ResourceUser(1,2)]*2,[ResourceUser(1,2),ResourceUser(1,3)],
                   [ResourceUser(i+1,i+1) for i in range(MAX_USERS+1)],None):
            with self.subTest(xs=repr(xs)[:80]):
                self.assertEqual(self.result(xs)["status"],"invalid_identity_list")
    def test_mixed_identities(self):
        r=self.result([ResourceUser(1,2),ResourceUser(2,3)],check=lambda x:x.pid==1)
        self.assertEqual((r["reported_users"],r["verified_users"],r["identity_unverified"]),(2,1,1))
    def test_no_read_mutation_of_file(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test.lock";p.write_bytes(b"synthetic")
            stat=p.stat()
            r=collect(p,lambda _: (0,[ResourceUser(1,2)]),lambda _:True)
            self.assertEqual(r["verified_users"],1)
            self.assertEqual(p.read_bytes(),b"synthetic")
            self.assertEqual(p.stat().st_mtime_ns,stat.st_mtime_ns)
    def test_missing_no_query(self):
        with tempfile.TemporaryDirectory() as td:
            r=collect(Path(td)/"missing", lambda _: self.fail("queried missing file"),lambda _:True)
            self.assertEqual(r["status"],"missing_or_changed")
    def test_change_during_query(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test";p.write_bytes(b"1")
            def query(x):
                x.write_bytes(b"22")
                return 0,[ResourceUser(1,2)]
            self.assertEqual(collect(p,query,lambda _:True)["status"],"missing_or_changed")
    @unittest.skipIf(os.name=="nt","symlink test does not require developer mode")
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"target";p.write_bytes(b"1")
            q=Path(td)/"link";q.symlink_to(p)
            self.assertEqual(collect(q,lambda _:self.fail("queried symlink"),lambda _:True)["status"],"missing_or_changed")

if __name__=="__main__":unittest.main()
