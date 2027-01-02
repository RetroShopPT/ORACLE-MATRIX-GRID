import os
import random
import subprocess
import unittest
from legacy_merge_projection import parse, projection, audit, expected, FAMILY

def row(x=0xffffffff,b=0x12345670,lo=28,answer=None,domain="m68k",family="merge"):
    return dict(domain=domain, family=family,
                prompt=f"M68K: Replace bits {lo+3}..{lo} of {x} with low nibble of {b} (LSB=0).",
                answer=str(expected(x,b,lo)) if answer is None and 0<=lo<=28 else answer)

def oracle(pairs):
    out=subprocess.check_output([os.environ["LEGACY_MERGE_REFERENCE"]],
                                input="".join(f"{x} {b} {lo}\n" for x,b,lo in pairs).encode(),
                                timeout=10)
    return list(map(int,out.splitlines()))

class MergeTests(unittest.TestCase):
    def test_boundary_low_and_high(self):
        self.assertEqual(expected(0xffffffff,0,28),0x0fffffff)
        self.assertEqual(expected(0,0xffffffff,28),0xf0000000)
        self.assertEqual(expected(0xffffffff,0,0),0xfffffff0)
        self.assertEqual(projection(row()),FAMILY+(28,0x0fffffff,0))
    def test_equivalent_overwritten_bits_and_source_high_bits(self):
        self.assertEqual(projection(row(0xff00ff00,0x1234567a,8)),
                         projection(row(0xff00f000,0xabcdef0a,8)))
    def test_different_offset_or_preserved_bits(self):
        self.assertNotEqual(projection(row(0,0,0)),projection(row(0,0,1)))
        self.assertNotEqual(projection(row(0,0,0)),projection(row(16,0,0)))
        self.assertNotEqual(projection(row(0,0,0)),projection(row(0,1,0)))
    def test_reject_grammar_domain_range_and_labels(self):
        for r in (row(domain="arm64"),row(family="carry"),row(x=-1),row(x=2**32),
                  row(b=2**32),row(lo=29),row(lo=-1),row(answer=True),
                  row(answer="0"),row(answer="0268435455")):
            self.assertIsNone(projection(r))
        for old,new in (("31..28","30..28"),("31..28","28..31"),("LSB=0","LSB=1"),
                        ("31..28","031..28"),("nibble","byte"),(").","). Extra")):
            r=row();r["prompt"]=r["prompt"].replace(old,new)
            self.assertIsNone(parse(r))
    def test_independent_c(self):
        rng=random.Random(301163)
        cases=[(x,b,lo) for x in (0,1,0x55555555,0xaaaaaaaa,0xffffffff)
                         for b in (0,1,15,16,0xffffffff) for lo in range(29)]
        cases += [(rng.getrandbits(32),rng.getrandbits(32),rng.randrange(29)) for _ in range(4096)]
        self.assertEqual(oracle(cases),[expected(*p) for p in cases])
    def test_audit_same_rows_preserve_baseline(self):
        old=row(family="other")
        cases=[old,row(),row(0x0fffffff,0,28),row(answer="0"),row(lo=29)]
        result=audit(cases,lambda r: ("existing",) if r is old else None,oracle)
        self.assertEqual((result["baseline_known"],result["candidate_known"],result["classified"]),(1,3,2))
        self.assertEqual((result["labels_rejected"],result["grammar_rejected"],result["distinct_merge_keys"]),(1,1,1))
        self.assertFalse(result["evaluation_admitted"])
    def test_reference_disagreement_and_cardinality(self):
        result=audit([row()],lambda _:None,lambda _: [0])
        self.assertEqual((result["classified"],result["reference_mismatch"],result["candidate_unknown"]),(0,1,1))
        with self.assertRaises(ValueError):audit([row()],lambda _:None,lambda _: [])
    def test_not_carry_family_or_only_result_identity(self):
        self.assertNotEqual(projection(row(0,0,0))[:2],("m68k","carry16-in1"))
        self.assertEqual(expected(0,0,0),expected(0,0,4))
        self.assertNotEqual(projection(row(0,0,0)),projection(row(0,0,4)))
