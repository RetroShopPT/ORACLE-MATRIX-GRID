import hashlib,json,tempfile,unittest
from pathlib import Path
from real_web45 import make_cases,key,pack_index,question,score,SPLITS
class Tests(unittest.TestCase):
    def test_disjoint_reproducible(self):
        old,_=make_cases(set(),42,2)
        keys=set(map(key,old))
        new,q=make_cases(keys,42,2)
        self.assertEqual(len(set(map(key,new))),20)
        self.assertFalse(set(map(key,new))&keys)
        self.assertEqual((new,q),make_cases(keys,42,2))
    def test_score_strict(self):
        self.assertTrue(score(" 42 ","42","stop"))
        for a,f in (("42","length"),("42","http_503"),("0x2a","stop"),("42 because","stop"),("", "stop")):
            self.assertFalse(score(a,"42",f))
    def test_frozen_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);hashes={}
            for s in SPLITS:
                raw=(json.dumps(dict(family="execute",prompt=question(0,1,2)))+"\n").encode()
                (p/(s+".jsonl")).write_bytes(raw);hashes[s]=hashlib.sha256(raw).hexdigest()
            (p/"manifest.json").write_text(json.dumps(dict(split_sha256=hashes)))
            keys,count,n=pack_index(p);self.assertEqual((len(keys),count,n),(1,3,3))
            (p/"test.jsonl").write_text("tampered")
            with self.assertRaises(ValueError):pack_index(p)
if __name__=="__main__":unittest.main()
