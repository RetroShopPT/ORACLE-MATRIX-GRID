"""C cross-check of public arithmetic labels used by synthetic attribution QA."""
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from bench_answer_attribution import ambiguous, run_fixture

class CarryFixture(unittest.TestCase):
    def test_compiled_reference_and_both_labels(self):
        cc=shutil.which("cc")
        if not cc:
            self.skipTest("C compiler unavailable")
        with tempfile.TemporaryDirectory() as d:
            binary=pathlib.Path(d)/"carry"
            subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",
                            str(pathlib.Path(__file__).with_name("carry_fixture.c")),
                            "-o",str(binary)],check=True,timeout=30)
            rows=[tuple(map(int,l.split())) for l in subprocess.check_output([str(binary)],text=True,timeout=5).splitlines()]
        self.assertEqual(len(rows),324)
        self.assertEqual(len({(a,b) for a,b,_ in rows}),324)
        observed=set()
        for a,b,carry in rows:
            # Independent subtraction inequality; upper halves cannot affect C.
            self.assertEqual(carry,int((b%65536)>65535-(a%65536)))
            observed.add(carry)
            x,y=ambiguous(str(carry))
            self.assertEqual(run_fixture(x,False),run_fixture(y,False))
            self.assertEqual(run_fixture(x,True)["answer_attribution"]["execute"]["exact_prefix_correct"],1)
            self.assertEqual(run_fixture(y,True)["answer_attribution"]["execute"]["exact_prefix_correct"],0)
        self.assertEqual(observed,{0,1})

if __name__=="__main__":unittest.main()
