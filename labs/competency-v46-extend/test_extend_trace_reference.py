"""Independent C bit-serial arithmetic and full-register trace qualification."""
import ctypes
from pathlib import Path
import tempfile
import subprocess
import unittest
from test_extend_trace import make_cases
from extend_trace import proposal_trace,verify_trace

HERE=Path(__file__).resolve().parent

class TraceReference(unittest.TestCase):
    def test_independent_bit_serial_sequences(self):
        with tempfile.TemporaryDirectory() as d:
            lib=Path(d)/"ref.so"
            subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",
                "-shared","-fPIC",str(HERE/"extended_ccr_reference.c"),"-o",str(lib)],check=True)
            fn=ctypes.CDLL(str(lib)).reference
            fn.argtypes=[ctypes.c_uint,ctypes.c_uint,ctypes.c_uint32,ctypes.c_uint32,
                         ctypes.c_uint,ctypes.c_uint]
            fn.restype=ctypes.c_uint64
            steps=0
            for initial,program in make_cases(4096,seed=2026122904):
                regs=list(initial[0]);flags=initial[1];ref=[]
                for op,n,a,b in program:
                    mod=1<<n
                    word=fn(op=="SUBX",n,regs[a]%mod,regs[b]%mod,flags[0],flags[2])
                    value=word&0xffffffff
                    flags=tuple((word>>(32+k))&1 for k in (4,3,2,1,0))
                    regs[b]=(regs[b]//mod)*mod+value
                    ref.append((tuple(regs),flags));steps+=1
                self.assertEqual(proposal_trace(initial,program),tuple(ref))
                self.assertTrue(verify_trace(initial,program,ref)["verified"])
            self.assertEqual(steps,24574)

if __name__=="__main__":unittest.main()
