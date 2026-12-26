from contextlib import contextmanager
import errno
import hashlib
from pathlib import Path
import tempfile
import subprocess
import sys
import os
import unittest

from preflight import PinError, LeaseUnavailable, labeled_leases, verified_leases, verify_pin


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "artifact"
        self.path.write_bytes(b"synthetic immutable artifact")
        self.digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.specs = [("worker", "a"), ("coordinator", "b")]
        self.events = []

    @contextmanager
    def acquire(self, target):
        self.events.append(("acquire", target))
        try:
            yield
        finally:
            self.events.append(("release", target))

    def test_hash_and_budget(self):
        self.assertEqual(verify_pin(self.path, self.digest), 28)
        self.assertEqual(verify_pin(self.path, self.digest, max_bytes=28), 28)
        with self.assertRaisesRegex(PinError, "exceeds_budget"):
            verify_pin(self.path, self.digest, max_bytes=27)

    def test_bad_pins_fail_before_acquisition(self):
        for pin in (self.digest[:-1], self.digest.upper(), self.digest + "0", "0"*64, None):
            with self.assertRaises(PinError):
                with verified_leases([(self.path, pin)], self.specs, self.acquire):
                    self.fail("body reached")
        self.assertEqual(self.events, [])

    def test_missing_and_directory(self):
        for p in (self.path.with_name("absent"), self.path.parent):
            with self.assertRaisesRegex(PinError, "artifact_unavailable"):
                verify_pin(p, self.digest)

    def test_second_check_under_lease(self):
        @contextmanager
        def changed(target):
            with self.acquire(target):
                if target == "b":
                    self.path.write_bytes(b"changed")
                yield
        with self.assertRaisesRegex(PinError, "artifact_pin_mismatch"):
            with verified_leases([(self.path, self.digest)], self.specs, changed):
                self.fail("body reached")
        self.assertEqual(self.events,[("acquire","a"),("acquire","b"),("release","b"),("release","a")])

    def test_failed_second_acquisition_unwinds_first(self):
        @contextmanager
        def denied(target):
            if target == "b":
                raise OSError(errno.EACCES, "private path must not appear")
            with self.acquire(target):
                yield
        with self.assertRaises(LeaseUnavailable) as ctx:
            with verified_leases([(self.path, self.digest)], self.specs, denied):
                self.fail("body reached")
        self.assertEqual(ctx.exception.label, "coordinator")
        self.assertEqual(ctx.exception.errno, errno.EACCES)
        self.assertNotIn("private", str(ctx.exception))
        self.assertEqual(self.events,[("acquire","a"),("release","a")])

    def test_success_and_body_error_unwind(self):
        with self.assertRaisesRegex(OSError, "body error"):
            with verified_leases([(self.path, self.digest)], self.specs, self.acquire):
                self.assertEqual(self.events,[("acquire","a"),("acquire","b")])
                raise OSError("body error")
        self.assertEqual(self.events[-2:],[("release","b"),("release","a")])

    def test_invalid_leases_do_not_acquire(self):
        for specs in ([], [("a","x"),("a","y")], [("private/path","x")]):
            with self.assertRaises(ValueError):
                with labeled_leases(specs,self.acquire):
                    self.fail("body reached")
        self.assertEqual(self.events,[])

    def test_native_lock_contention_and_release(self):
        # Real OS lock in an isolated file, never the deployed coordinator.
        child_code = """import os,sys
with open(sys.argv[1],"r+b") as f:
    if os.name=="nt":
        import msvcrt
        msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    else:
        import fcntl
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
    print("locked",flush=True)
    sys.stdin.readline()
"""
        path=self.path.with_name("synthetic.lock")
        path.write_bytes(b"0")
        @contextmanager
        def native(p):
            with p.open("r+b") as f:
                if os.name=="nt":
                    import msvcrt
                    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                try:
                    yield
                finally:
                    f.seek(0)
                    if os.name=="nt":
                        msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
                    else:
                        fcntl.flock(f,fcntl.LOCK_UN)
        child=subprocess.Popen([sys.executable,"-B","-u","-c",child_code,str(path)],
                               stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(),"locked")
            with self.assertRaises(LeaseUnavailable) as ctx:
                with labeled_leases([("worker",path)],native):
                    self.fail("body reached")
            self.assertEqual(ctx.exception.label,"worker")
            self.assertIsInstance(ctx.exception.errno,int)
        finally:
            try:
                child.communicate("\n",timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()
                raise
        self.assertEqual(child.returncode,0)
        with labeled_leases([("worker",path)],native):
            pass
        self.assertEqual(path.read_bytes(),b"0")

    def test_baseline_bad_pin_consumes_lease_candidate_does_not(self):
        bad = self.digest[:-1]  # synthetic evidence of truncated hash
        # Original flow: verify only after both leases acquired.
        with self.assertRaises(ValueError):
            with self.acquire("a"), self.acquire("b"):
                if hashlib.sha256(self.path.read_bytes()).hexdigest() != bad:
                    raise ValueError("input_pin_mismatch")
        self.assertEqual(len([x for x in self.events if x[0]=="acquire"]),2)
        self.events.clear()
        with self.assertRaisesRegex(PinError,"invalid_sha256_pin"):
            with verified_leases([(self.path,bad)],self.specs,self.acquire):
                self.fail("body reached")
        self.assertEqual(self.events,[])


if __name__ == "__main__":
    unittest.main()
