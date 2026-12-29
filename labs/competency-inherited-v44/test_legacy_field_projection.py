import os
import random
import subprocess
import unittest
from legacy_field_projection import parse, projection, audit, expected, FAMILY

def row(x=0xffffffff, hi=31, lo=0, answer=None, domain="m68k", family="field"):
    return dict(domain=domain, family=family,
                prompt=f"M68K: Extract bits {hi}..{lo} inclusive of {x} (LSB=0).",
                answer=str(expected(x,hi,lo)) if answer is None and 0<=lo<=hi<32 else answer)

def oracle(cases):
    out=subprocess.check_output([os.environ["LEGACY_FIELD_REFERENCE"]],
                                input="".join(f"{x} {hi} {lo}\n" for x,hi,lo in cases).encode(),
                                timeout=10)
    return list(map(int,out.splitlines()))

class FieldTests(unittest.TestCase):
    def test_boundary_and_full_width(self):
        self.assertEqual(expected(0xffffffff,31,0),0xffffffff)
        self.assertEqual(expected(0x80000000,31,31),1)
        self.assertEqual(expected(1,0,0),1)
        self.assertEqual(expected(0x7fffffff,31,31),0)
        self.assertEqual(projection(row()),FAMILY+(31,0,0xffffffff))
    def test_ignore_unselected_bits(self):
        self.assertEqual(projection(row(0xff00aaff,15,8)),projection(row(0x0000aa00,15,8)))
    def test_distinct_position_width_and_value(self):
        self.assertNotEqual(projection(row(0,0,0)),projection(row(0,1,1)))
        self.assertNotEqual(projection(row(0,0,0)),projection(row(0,1,0)))
        self.assertNotEqual(projection(row(0,0,0)),projection(row(1,0,0)))
    def test_reject_grammar_domain_range_and_labels(self):
        for r in (row(domain="arm64"),row(family="merge"),row(x=-1),row(x=2**32),
                  row(hi=32),row(hi=0,lo=1),row(lo=-1),row(answer=True),
                  row(answer="0"),row(answer="04294967295"),row(answer="4294967295\n")):
            self.assertIsNone(projection(r))
        for old,new in (("31..0","031..0"),("inclusive","exclusive"),("LSB=0","LSB=1"),
                        ("31..0","31...0"),(").","). Extra")):
            r=row();r["prompt"]=r["prompt"].replace(old,new)
            self.assertIsNone(parse(r))
    def test_independent_c(self):
        rng=random.Random(301164)
        cases=[(x,hi,lo) for x in (0,1,0x55555555,0xaaaaaaaa,0xffffffff)
                          for hi in range(32) for lo in range(hi+1)]
        for _ in range(4096):
            hi=rng.randrange(32);cases.append((rng.getrandbits(32),hi,rng.randrange(hi+1)))
        self.assertEqual(oracle(cases),[expected(*p) for p in cases])
    def test_audit_same_rows_preserve_baseline(self):
        old=row(family="other")
        cases=[old,row(0xf0ff,15,8),row(0xf000,15,8),row(answer="0"),row(hi=32)]
        result=audit(cases,lambda r: ("existing",) if r is old else None,oracle)
        self.assertEqual((result["baseline_known"],result["candidate_known"],result["classified"]),(1,3,2))
        self.assertEqual((result["labels_rejected"],result["grammar_rejected"],result["distinct_field_keys"]),(1,1,1))
        self.assertFalse(result["evaluation_admitted"])
    def test_reference_disagreement_and_cardinality(self):
        result=audit([row()],lambda _:None,lambda _: [0])
        self.assertEqual((result["classified"],result["reference_mismatch"],result["candidate_unknown"]),(0,1,1))
        with self.assertRaises(ValueError):audit([row()],lambda _:None,lambda _: [])
    def test_separate_from_replace_and_carry(self):
        key=projection(row(0,3,0))
        self.assertNotEqual(key[:2],("m68k","replace-nibble-u32"))
        self.assertNotEqual(key[:2],("m68k","carry16-in1"))
