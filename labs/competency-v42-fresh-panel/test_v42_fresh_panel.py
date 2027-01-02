import unittest
from v42_fresh_panel import canonical, parse, score

def row(p,ans,domain="m68k",family="ring"):
    return dict(domain=domain,family=family,prompt=domain.upper()+": "+p,answer=str(ans))

class PanelTests(unittest.TestCase):
    def test_ring_alias(self):
        a=row("Ring capacity 16, one empty slot. Read index=50 modulo capacity, write index=5 modulo capacity. Free slots?",12)
        b=row("Ring capacity 16, one empty slot. Read index=2 modulo capacity, write index=21 modulo capacity. Free slots?",12,"c")
        self.assertEqual(canonical(a),canonical(b))
    def test_bad_labels(self):
        a=row("Ring capacity 16, one empty slot. Read index=50 modulo capacity, write index=5 modulo capacity. Free slots?",13)
        with self.assertRaises(ValueError): canonical(a)
    def test_parser(self):
        self.assertEqual(parse(" 32 "),32)
        for x in ("-1","1.0","1 2","4294967296","１",None):self.assertIsNone(parse(x))
    def test_scores(self):
        a=row("Ring capacity 16, one empty slot. Read index=50 modulo capacity, write index=5 modulo capacity. Free slots?",12)
        b=row("Ring capacity 16, one empty slot. Read index=51 modulo capacity, write index=5 modulo capacity. Free slots?",13)
        p=[a,b]
        t=score(p,[(0,None,12),(1,13,12)])["total"]
        self.assertEqual((t["base"],t["candidate"],t["wins"],t["losses"],t["base_invalid"]),(1,1,1,1,1))
        for bad in ([(0,12,12)],[(1,12,12),(0,13,13)]):
            with self.assertRaises(ValueError):score(p,bad)
        with self.assertRaises(ValueError):score([a,a],[(0,12,12),(1,12,12)])
if __name__=="__main__":unittest.main()
