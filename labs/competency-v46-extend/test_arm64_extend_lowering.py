"""Independent C bit-serial oracle + executable lowering model and C backend."""
import ctypes
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch
import random
import arm64_extend_lowering as candidate
import extended_ccr as baseline
import test_extended_ccr as original
import test_extended_route_parity as parity

HERE=Path(__file__).resolve().parent

class LoweredReference(original.CCRTests):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        lib=Path(cls.tmp.name)/"lower.so"
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                        "-shared","-fPIC",str(HERE/"arm64_extend_native.c"),"-o",str(lib)],check=True)
        cls.lowered=ctypes.CDLL(str(lib))
        cls.lowered.arm64_lowered.argtypes=cls.lib.reference.argtypes
        cls.lowered.arm64_lowered.restype=ctypes.c_uint64
        cls.lowered.arm64_native_available.restype=ctypes.c_int

    def setUp(self):
        super().setUp()
        ctx=patch.multiple(original,extended_ccr=candidate.extended_ccr,
                           lookup_extended=candidate.lookup_extended,
                           experimental_route=candidate.experimental_route)
        ctx.start()
        self.addCleanup(ctx.stop)

    def compare(self, op,n,a,b,x,z):
        super().compare(op,n,a,b,x,z)
        ref=self.lib.reference(op=="SUBX",n,a,b,x,z)
        self.assertEqual(self.lowered.arm64_lowered(op=="SUBX",n,a,b,x,z),ref)

    def test_padding_and_sticky_z_counterexamples(self):
        for width in (8,16,32):
            sign=1<<(width-1);mask=(1<<width)-1
            cases=(("ADDX",mask,0,1,1),("ADDX",0,sign-1,1,0),
                   ("SUBX",0,0,1,1),("SUBX",mask,0,1,1),
                   ("SUBX",0,sign,1,1),("ADDX",0,0,0,0))
            for op,a,b,x,z in cases:self.compare(op,width,a,b,x,z)
        # ARM Z observes padding, so even an actual ARM Z=0 may decode
        # to an M68K sticky Z=1. M68K prior Z=0 cannot become 1.
        op,a,b,c,k,z=candidate.lower("ADDX",8,0,0,0,1)
        raw,flags=candidate.arm32_model(op,a,b,c)
        self.assertNotEqual(raw,0)
        self.assertEqual(flags[1],0)
        self.assertEqual(candidate.extended_ccr("ADDX",8,0,0,0,1)[1][2],1)

    def test_c_contract_invalid(self):
        for args in ((2,8,0,0,0,0),(0,0,0,0,0,0),(0,64,0,0,0,0),
                     (0,8,256,0,0,0),(1,8,0,256,0,0),(1,16,0,0,2,0),
                     (1,32,0,0,0,2)):
            self.assertEqual(self.lowered.arm64_lowered(*args), (1<<64)-1)

    def test_preserve_full_data_register(self):
        rng=random.Random(71229)
        for width in (8,16,32):
            for _ in range(512):
                old=rng.getrandbits(32); low=rng.getrandbits(width)
                want=(old//(1<<width))*(1<<width)+low
                self.assertEqual(candidate.merge_data_register(old,low,width),want)
        for args in ((0,256,8),(-1,0,16),(True,0,8),(0,0,64)):
            with self.assertRaises(ValueError):candidate.merge_data_register(*args)

class PinnedParity(parity.RouteParity):
    def setUp(self):
        super().setUp()
        ctx=patch.multiple(parity,BASE=baseline,CAND=candidate)
        ctx.start()
        self.addCleanup(ctx.stop)

if __name__=="__main__":
    unittest.main()
