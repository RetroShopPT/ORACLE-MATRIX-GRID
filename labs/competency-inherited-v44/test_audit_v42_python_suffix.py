"""Synthetic public fixtures, not the live candidate or evaluation set."""
import unittest
import test_audit_v42_c_suffix as cfixture
from audit_v42_c_suffix import audit as previous
from audit_v42_python_suffix import audit, ring_key, overlap


def ring(cap, read, write):
    return f"PYTHON: Ring capacity {cap}, one empty slot. Read index={read} modulo capacity, write index={write} modulo capacity. Free slots?"


def fixture():
    # Build three independently hashed synthetic reports with the same
    # shape as the established C witness, then pin them as Python.
    f = cfixture.SuffixTests()
    f.setUp()
    for i, row in enumerate(f.rows):
        row.update(domain="python",prompt=f"PYTHON: synthetic {i}")
    f.rows[0]["prompt"]=ring(7,2,4)
    f.rows[280]["prompt"]=ring(7,16,25)  # residues 2,4
    f.rows[291]["prompt"]=f.rows[1]["prompt"]  # known ancestor exposure
    f.rows[281]["prompt"]=ring(7,3,5)  # same result, different inputs
    f.rebuild(lambda _,r:r.update(domain="python"))
    return f


def count_free(cap, r, w):
    # Independent state walk on normalized indices, not modulo subtraction.
    count = 0
    pos = w
    for _ in range(cap):
        pos += 1
        if pos == cap:
            pos = 0
        if pos == r:
            return count
        count += 1
    raise AssertionError("ring did not close")


class PythonSuffixTests(unittest.TestCase):
    def setUp(self):
        f=fixture()
        self.f=f
        self.addCleanup(f.doCleanups)

    def call(self, fn=audit, **kw):
        f=self.f
        return fn(f.runs,f.bank,f.names[-1],f.pin,f.rev,**kw)

    def test_baseline_rejects_python_candidate(self):
        with self.assertRaisesRegex(ValueError,"unsupported experiment provenance"):
            self.call(previous)

    def test_partial_coverage_and_no_admission(self):
        a=self.call()
        self.assertEqual((a["status"],a["known_reports"],a["verified_parent_links"],a["known_train"]),
                         ("legacy_unknown",3,2,240))
        v=a["metrics"]["known_prior_train_to_validation"]
        t=a["metrics"]["known_prior_train_to_test"]
        self.assertEqual((v["exact_hits"],v["native_projected_hits"],v["native_target_recognized"],v["semantic_unqualified_target_rows"]),(0,1,2,8))
        self.assertEqual((t["exact_hits"],t["semantic_unqualified_target_rows"]),(1,10))
        for k in ("evaluation_admitted","anchored_independent_evaluation",
                  "semantic_independence_verified","model_evaluated","training","promoted"):
            self.assertIs(a[k],False)

    def test_explicit_fresh_root_is_not_independent_anchor(self):
        f=self.f
        def change(i, report):
            report["domain"]="python"
            if i==0:
                report["prior_experimental"]=False
                report["lineage"]=dict(schema=1, mode="fresh", parent=None,
                    artifacts=cfixture.artifact_hashes(f.runs/f.names[i]))
        f.rebuild(change)
        a=self.call()
        self.assertEqual(a["status"],"explicit_fresh_unanchored")
        self.assertFalse(a["anchored_independent_evaluation"])
        self.assertFalse(a["evaluation_admitted"])
        self.assertFalse(a["semantic_independence_verified"])

    def test_parent_tamper(self):
        p=self.f.runs/self.f.names[0]/"adapter"/"adapter_model.safetensors"
        p.write_bytes(b"synthetic tamper")
        with self.assertRaisesRegex(ValueError,"parent artifact mismatch"):
            self.call()

    def test_wrong_report_domain_and_bank_row_domain(self):
        f=self.f
        f.rebuild(lambda i,r:r.update(domain="c" if i==1 else "python"))
        with self.assertRaisesRegex(ValueError,"unsupported experiment provenance"):
            self.call()
        f.rows[100]["domain"]="c"
        f.rebuild(lambda _,r:r.update(domain="python"))
        with self.assertRaisesRegex(ValueError,"unexpected batch domain or size"):
            self.call()

    def test_bound_and_unknown(self):
        for prompt in (ring(0,0,0),ring(1,0,0),ring(7,-1,0),
                       ring(2**32,0,0),ring(7,2**32,0),ring(7,0,2**32),
                       ring(7,"00",0),ring(7,1,0)+" extra",ring(7,1,0).replace("PYTHON:","C:"),
                       ring(7,1,0).replace("one empty slot","all slots"),"x"*10000,None):
            self.assertIsNone(ring_key(prompt))
        self.assertEqual(ring_key(ring(2**32-1,2**32-1,0)),(2**32-1,0,0))
        v=overlap([{"prompt":"unknown"}],[{"prompt":"unknown"}])
        self.assertEqual((v["exact_hits"],v["native_projected_hits"],v["semantic_unqualified_target_rows"]),(1,0,1))

    def test_exhaustive_small_rings(self):
        n=0
        for cap in range(2,33):
            for r in range(cap):
                for w in range(cap):
                    self.assertEqual(ring_key(ring(cap,r+2*cap,w+3*cap)),(cap,r,w))
                    self.assertEqual(count_free(cap,r,w),(r-w-1)%cap)
                    self.assertNotEqual(ring_key(ring(cap,r,w)),ring_key(ring(cap,(r+1)%cap,(w+1)%cap)))
                    n+=1
        self.assertEqual(n,11439)


if __name__ == "__main__":
    unittest.main()
