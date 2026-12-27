import errno
import inspect
import unittest
from contextlib import contextmanager
from lease_phase_evidence import acquisition_phase
from preflight import labeled_leases, LeaseUnavailable

def fail():
    raise OSError(errno.EACCES, "synthetic-private-marker")

@contextmanager
def lock_fixture(stage):
    if stage == "path_check": fail()  # phase:path_check
    if stage == "file_open": fail()  # phase:file_open
    if stage == "byte_lock": fail()  # phase:byte_lock
    if stage == "flock": fail()  # phase:flock
    if stage == "unmapped": fail()
    yield

def phase_map(fn):
    lines, start = inspect.getsourcelines(fn)
    return {start+i: line.split("# phase:")[1].strip()
            for i,line in enumerate(lines) if "# phase:" in line}

def invoke(stage):
    try:
        with lock_fixture(stage):
            raise AssertionError("unexpected acquisition")
    except OSError as e:
        return e

class LeasePhaseTests(unittest.TestCase):
    def test_equal_errno_distinct_callsites(self):
        for phase in ("path_check","file_open","byte_lock","flock"):
            e=invoke(phase)
            self.assertEqual(e.errno, errno.EACCES)
            self.assertEqual(acquisition_phase(e,lock_fixture.__wrapped__,phase_map(lock_fixture.__wrapped__)),phase)

    def test_unmapped_unknown(self):
        self.assertEqual(acquisition_phase(invoke("unmapped"),lock_fixture.__wrapped__,phase_map(lock_fixture.__wrapped__)),"unknown")

    def test_bad_map_and_wrong_code(self):
        e=invoke("file_open")
        for bad in ({}, {1:"file_open"}, {True:"file_open"}, {next(iter(phase_map(lock_fixture.__wrapped__))):"owner_proven"}):
            self.assertEqual(acquisition_phase(e,lock_fixture.__wrapped__,bad),"unknown")
        self.assertEqual(acquisition_phase(e,fail,phase_map(lock_fixture.__wrapped__)),"unknown")

    def test_no_traceback_and_non_oserror(self):
        for e in (OSError(errno.EACCES,"private"),ValueError("private")):
            self.assertEqual(acquisition_phase(e,lock_fixture.__wrapped__,phase_map(lock_fixture.__wrapped__)),"unknown")

    def test_existing_wrapper_preserves_context_and_does_not_retry(self):
        calls=[]
        def acquire(stage):
            calls.append(stage)
            return lock_fixture(stage)
        with self.assertRaises(LeaseUnavailable) as ctx:
            with labeled_leases([("worker","byte_lock")],acquire):
                self.fail("unexpected acquisition")
        self.assertEqual(calls,["byte_lock"])
        refusal=ctx.exception
        self.assertEqual(refusal.evidence["category"],"access_or_lock_ambiguous")
        self.assertFalse(refusal.evidence["lock_owner_proven"])
        self.assertFalse(refusal.evidence["retry_authorized"])
        self.assertEqual(acquisition_phase(refusal.__context__,lock_fixture.__wrapped__,
                                           phase_map(lock_fixture.__wrapped__)),"byte_lock")

    def test_private_message_not_returned(self):
        r=acquisition_phase(invoke("byte_lock"),lock_fixture.__wrapped__,phase_map(lock_fixture.__wrapped__))
        self.assertNotIn("synthetic-private-marker",r)

if __name__=="__main__":unittest.main()
