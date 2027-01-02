import copy
import hashlib
import unittest
from audit_checkpoint import validate_experiment, CheckpointEvidenceError

def h(n): return hashlib.sha256(str(n).encode()).hexdigest()

def fixture():
    kw = dict(expected_completed=60, expected_total=100, block_size=20,
              verified_receipts=[h(0),h(1),h(2)],verified_tip=h("tip"))
    a=dict(schema=1,experiment=dict(completed=60,tip=kw["verified_tip"],
                ordered_receipt_sha256=kw["verified_receipts"][:]))
    return a,kw

# Vary independent faults. Expected classifications derive from the flags.
def cases():
    for mask in range(256):
        a,k=fixture()
        if mask & 1: a["schema"]=True
        if mask & 2: a["experiment"]["completed"]=False
        if mask & 4: a["experiment"]["completed"]=40
        if mask & 8: a["experiment"]["tip"]=h("other")
        if mask & 16: a["experiment"]["ordered_receipt_sha256"].reverse()
        if mask & 32: a["experiment"]["ordered_receipt_sha256"][1]=h(0)
        if mask & 64: a["experiment"]["ordered_receipt_sha256"].pop()
        if mask & 128: a["experiment"]=10
        yield mask==0,a,k

class GuardTests(unittest.TestCase):
    def test_mask_matrix(self):
        for good,a,k in cases():
            if good: self.assertEqual(validate_experiment(a,**k)["completed"],60)
            else:
                with self.assertRaises(CheckpointEvidenceError):
                    validate_experiment(a,**k)

    def test_does_not_mutate_inputs(self):
        a,k=fixture();before=copy.deepcopy((a,k))
        validate_experiment(a,**k)
        self.assertEqual((a,k),before)

    def test_independent_references(self):
        a,k=fixture()
        for delta in (dict(expected_completed=True),dict(block_size=0),
                      dict(expected_total=40),dict(verified_receipts=[h(0)]*3),
                      dict(verified_tip=None),dict(expected_completed=61)):
            with self.assertRaises(CheckpointEvidenceError):
                validate_experiment(a,**(k|delta))

    def test_terminal_partial(self):
        a,k=fixture()
        a["experiment"]["completed"]=55
        k.update(expected_total=55,expected_completed=55)
        self.assertEqual(validate_experiment(a,**k)["completed"],55)

    def test_baseline_local_check_misses_payload_mutation(self):
        a,k=fixture(); prior=a["experiment"]
        self.assertIsInstance(prior,dict)
        # A later local-loop assignment can replace the field before serialization.
        a["experiment"]=10
        with self.assertRaises(CheckpointEvidenceError):
            validate_experiment(a,**k)

if __name__=="__main__":unittest.main()
