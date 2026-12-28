import ctypes
import os
from pathlib import Path
import random
import subprocess
import tempfile
import unittest
from extended_ccr import extended_ccr, lookup_extended, experimental_route

HERE=Path(__file__).resolve().parent

class CCRTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        path=Path(cls.tmp.name)/"ref.so"
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        "-shared","-fPIC",str(HERE/"extended_ccr_reference.c"),"-o",str(path)],check=True)
        cls.lib=ctypes.CDLL(str(path))
        cls.lib.reference.argtypes=[ctypes.c_uint,ctypes.c_uint,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_uint,ctypes.c_uint]
        cls.lib.reference.restype=ctypes.c_uint64

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def compare(self, op,n,a,b,x,z):
        r, flags=extended_ccr(op,n,a,b,x,z)
        ref=self.lib.reference(op=="SUBX",n,a,b,x,z)
        self.assertEqual((r,flags),(ref&0xffffffff,tuple((ref>>(32+k))&1 for k in (4,3,2,1,0))))

    def test_exhaustive_byte(self):
        for op in ("ADDX","SUBX"):
            for a in range(256):
                for b in range(256):
                    for x in (0,1):
                        for z in (0,1):
                            self.compare(op,8,a,b,x,z)

    def test_wide_edges_and_unseen_random(self):
        rng=random.Random(2026122817)
        for n in (16,32):
            h=1<<(n-1)
            edge=(0,1,h-1,h,h+1,2*h-1)
            pairs=[(a,b) for a in edge for b in edge]
            pairs.extend((rng.getrandbits(n),rng.getrandbits(n)) for _ in range(2048))
            for op in ("ADDX","SUBX"):
                for a,b in pairs:
                    for x in (0,1):
                        for z in (0,1):self.compare(op,n,a,b,x,z)

    def test_multiword_chain(self):
        rng=random.Random(2026122818)
        for op in ("ADDX","SUBX"):
            for _ in range(2048):
                a,b=(rng.getrandbits(64),rng.getrandbits(64))
                x=rng.getrandbits(1); initial_x=x; z=1; combined=0
                for shift in (0,16,32,48):
                    v,flags=extended_ccr(op,16,(a>>shift)&65535,(b>>shift)&65535,x,z)
                    combined|=v<<shift
                    x,z=flags[0],flags[2]
                raw=b+a+initial_x if op=="ADDX" else b-a-initial_x
                self.assertEqual(combined,raw&((1<<64)-1))
                self.assertEqual(x,int(raw<0 or raw>=1<<64))
                self.assertEqual(z,int(combined==0))

    def test_sticky_zero_and_input_extend(self):
        self.assertEqual(extended_ccr("ADDX",8,255,0,1,1),(0,(1,0,1,0,1)))
        self.assertEqual(extended_ccr("ADDX",8,255,0,1,0),(0,(1,0,0,0,1)))
        self.assertEqual(extended_ccr("SUBX",8,255,0,1,1),(0,(1,0,1,0,1)))
        self.assertEqual(extended_ccr("SUBX",8,0,128,1,1),(127,(0,0,0,1,0)))

    def test_original_width_and_flag_validation(self):
        for args in [("ADD",8,0,0,0,0),("ADDX",7,0,0,0,0),("ADDX",8,256,0,0,0),
                     ("SUBX",8,-1,0,0,0),("SUBX",8,0,0,True,0),("ADDX",8,0,0,0,2)]:
            with self.assertRaises(ValueError):extended_ccr(*args)

    def test_route_strict_and_fallback(self):
        accepted="M68K ADDX.B SRC=0XFF DST=0 X=1 Z=1"
        self.assertEqual(lookup_extended(accepted)["answer"],"ADDX.B dst=0x00 | X=1 N=0 Z=1 V=0 C=1")
        for q in ["M68K ADDX.B SRC=256 DST=0 X=1 Z=1","M68K ADDX.B SRC=1 DST=2 X=0",
                  "M68K SUBX.W SRC=1 DST=2 X=2 Z=1","M68K ADDX.L SRC=1 DST=2 X=0 Z=0 extra",
                  "M68K ADDX.B SRC=-1 DST=0 X=1 Z=1","M68K ADD.B SRC=1 DST=2","x"*161]:
            self.assertIsNone(lookup_extended(q))
            sentinel=object()
            self.assertIs(experimental_route(q,lambda _:sentinel),sentinel)
        self.assertEqual(experimental_route(accepted,lambda _:self.fail("fallback called")),lookup_extended(accepted))

if __name__=="__main__":
    unittest.main()
