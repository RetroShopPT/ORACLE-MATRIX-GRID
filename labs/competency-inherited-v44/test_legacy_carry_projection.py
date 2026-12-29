import os
import random
import subprocess
import unittest
from legacy_carry_projection import parse, projection, audit, FAMILY16

def row(a=65535,b=0,answer="1",domain="m68k",family="carry"):
    return dict(domain=domain, family=family,
           prompt=f"M68K: Add low 16 bits of {a} and {b} with carry-in 1. Return carry-out.",
           answer=answer)

def oracle(pairs):
    exe=os.environ["LEGACY_CARRY_REFERENCE"]
    out=subprocess.check_output([exe],input="".join(f"{a} {b}\n" for a,b in pairs).encode(),
                                timeout=10)
    return list(map(int,out.splitlines()))

class LegacyTests(unittest.TestCase):
    def test_mask_and_commutation(self):
        self.assertEqual(projection(row(0x1234ffff,0xabcd0000)),FAMILY16+(0,65535))
        self.assertEqual(projection(row()),projection(row(0,65535)))
    def test_boundary_and_zero(self):
        self.assertEqual(projection(row(65534,0,"0")),FAMILY16+(0,65534))
        self.assertEqual(projection(row(0,0,"0")),FAMILY16+(0,0))
    def test_reject_wrong_width_cin_prefix_suffix(self):
        for old,new in (("low 16","low 8"),("carry-in 1","carry-in 0"),("M68K:","ARM64:"),
                        ("Return carry-out.","Return carry-out. Extra"),("65535","065535")):
            r=row();r["prompt"]=r["prompt"].replace(old,new)
            self.assertIsNone(projection(r))
    def test_reject_bad_domain_family_values(self):
        for r in (row(domain="arm64"),row(family="other"),row(-1),row(2**32),
                  row(answer="0"), row(answer=True), row(answer="1\n")):
            self.assertIsNone(projection(r))
    def test_real_c_independent_boundaries_and_new_cases(self):
        rng=random.Random(301162)
        pairs=[(a,b) for a in (0,1,255,256,32767,32768,65534,65535)
                        for b in (0,1,255,256,32767,32768,65534,65535)]
        pairs += [(rng.randrange(65536),rng.randrange(65536)) for _ in range(4096)]
        self.assertEqual(oracle(pairs),[(a+b+1)>>16 for a,b in pairs])
    def test_same_rows_preserve_baseline_and_wrong_label(self):
        old=row(family="other")
        items=[old,row(),row(0,65535),row(answer="0"),row(2**32)]
        res=audit(items,lambda r: ("existing",) if r is old else None,oracle)
        self.assertEqual((res["baseline_known"],res["candidate_known"],res["classified"]), (1,3,2))
        self.assertEqual((res["distinct_carry16_keys"],res["potential_byte_pair_overlap"]), (1,1))
        self.assertEqual((res["labels_rejected"],res["grammar_rejected"]), (1,1))
        self.assertFalse(res["evaluation_admitted"])
    def test_wrong_reference_retains_unknown(self):
        res=audit([row()],lambda _:None,lambda _: [0])
        self.assertEqual((res["classified"],res["reference_mismatch"],res["candidate_unknown"]), (0,1,1))
        with self.assertRaises(ValueError):audit([row()],lambda _:None,lambda _: [])
    def test_width_not_equal_byte_carry(self):
        a,b=255,1
        self.assertEqual(oracle([(a,b)]),[0])
        self.assertEqual((a+b)>>8,1)
        self.assertNotEqual(projection(row(a,b,"0"))[:2],("m68k","add.b-c"))
