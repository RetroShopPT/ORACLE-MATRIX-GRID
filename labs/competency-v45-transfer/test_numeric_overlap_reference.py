import pathlib,random,subprocess,tempfile,shutil,unittest
from numeric_overlap import word_carry
from bench_numeric_overlap import fixtures,baseline,candidate,counts

class ReferenceTests(unittest.TestCase):
    def test_controlled_overlap_reference(self):
        c,r,e=fixtures()
        self.assertEqual(counts(baseline(c,r),e,len(c)),dict(correct=60,false_accept=60,false_reject=0,detected=20))
        self.assertEqual(candidate(c,r),e)
    def test_c11_reference(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("C compiler unavailable")
        rng=random.Random(479321)
        rows=[(rng.getrandbits(32),rng.getrandbits(32)) for _ in range(1024)]
        rows += [(hi|a,hj|b) for hi in (0,0x12340000,0xffff0000)
                 for hj in (0,0x43210000,0xffff0000)
                 for a in (0,1,0x7fff,0x8000,0xfffe,0xffff)
                 for b in (0,1,0x7fff,0x8000,0xfffe,0xffff)]
        with tempfile.TemporaryDirectory() as d:
            binary=pathlib.Path(d)/"reference"
            subprocess.run([cc,"-std=c11","-Wall","-Wextra","-Werror","-O2",str(pathlib.Path(__file__).with_name("carry_reference.c")),"-o",str(binary)],check=True,timeout=30)
            result=subprocess.run([str(binary)],input="".join(f"{a} {b}\n" for a,b in rows),text=True,capture_output=True,check=True,timeout=5)
        self.assertEqual([int(x) for x in result.stdout.splitlines()],[word_carry(a,b) for a,b in rows])

if __name__=="__main__":unittest.main()
