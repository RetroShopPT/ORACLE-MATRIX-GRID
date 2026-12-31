import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import ring_holdout as r


class RingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = r.select(set())
        cls.m = dict(purpose="evaluation_only", cases=cls.cases)
        cls.pin = r.fingerprint(cls.m)

    def test_reference(self):
        self.assertEqual(r.verify_pool(), "ba5acc64cef437e0682fea4f3218f5b47de64e6e3ae9c8062a87a87a509e3b48")

    def test_wrap(self):
        self.assertEqual(r.trace(8, 8, 0), (0, 0, 0, 7))
        self.assertEqual(r.trace(8, 0, 0xffffffff), (0, 7, 7, 0))
        self.assertEqual(r.trace(8, 15, 2), (7, 2, 3, 4))
        for args in [(0,1,1),(3,1,2),(4,True,0),(2,-1,1),(32,1,2**32)]:
            with self.assertRaises(ValueError):
                r.trace(*args)

    def test_replace(self):
        keys = lambda cases: {(c["n"], c["x"] % c["n"], c["y"] % c["n"]) for c in cases}
        excluded = keys(self.cases)
        self.assertEqual(len(excluded), 64)
        after = r.select(excluded)
        self.assertFalse(excluded & keys(after))
        self.assertEqual(len(keys(after)),64)
        self.assertEqual(after, r.select(excluded))

    def test_exhausted(self):
        with self.assertRaisesRegex(ValueError, "exhausted"):
            r.select({(32,x,x) for x in range(32)})

    def test_bank_pins(self):
        with TemporaryDirectory() as d:
            f = Path(d)/"file"
            f.write_bytes(b"a")
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                r.index_banks([f,f],["a","b"])
            with self.assertRaisesRegex(ValueError,"truncated"):
                r.index_banks([f,f],[hashlib.sha256(b"a").hexdigest(),"b"])

    def test_both_modes(self):
        for mode in ("direct","steps"):
            replies = []
            for c in self.cases:
                steps = r.trace(c["n"],c["x"],c["y"])
                text = str(steps[-1]) if mode=="direct" else " ".join(map(str,steps))
                replies.append((c["id"], text))
            result = r.score(self.m,self.pin,mode,reversed(replies))
            self.assertEqual(result["counts"], {"ok":64})
            self.assertEqual(result["final_correct"],64)
            self.assertEqual([x["id"] for x in result["items"]], [i for i,_ in replies])

    def test_diagnostics(self):
        uid = self.cases[0]["id"]
        result = r.score(self.m,self.pin,"steps",[(uid,"16 16 1 31")])
        self.assertEqual(result["counts"],{"used":1,"missing":63})
        self.assertEqual(result["final_correct"],1)
        for text in ["31.", "31 31", "31\nwhy","031","٣١","+"+"1"*80,None]:
            result = r.score(self.m,self.pin,"direct",[(uid,text)])
            self.assertEqual(result["counts"]["format"],1)

    def test_reject(self):
        item = (self.cases[0]["id"],"0")
        for data in [[item,item],[("unknown","0")]]:
            with self.assertRaises(ValueError):
                r.score(self.m,self.pin,"direct",data)
        with self.assertRaises(ValueError):
            r.score(self.m,"invalid","steps",[])
        with self.assertRaises(ValueError):
            r.score(self.m,self.pin,"bad",[])
