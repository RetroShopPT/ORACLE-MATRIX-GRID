import unittest
from move_destination import cases, insert, requests, parse, evaluate


class Destination(unittest.TestCase):
    def setUp(self):
        self.panel = cases([])
        self.good = [(x,y,k,insert(x,y,k),1+k//16,2-k//16) for x,y,k in self.panel]

    def test_trace(self):
        for i in range(65536):
            x = i*65536 + (i^0x55aa)
            y = (i^0xffff)*65536 + (257*i+19)%65536
            for k in (0,16):
                d = x.to_bytes(4,"big")
                if k:
                    d = d[2:] + d[:2]
                d = d[:2] + y.to_bytes(4,"big")[2:]
                if k:
                    d = d[2:] + d[:2]
                self.assertEqual(insert(x,y,k), int.from_bytes(d,"big"))

    def test_teaching(self):
        for k,r in [(0,0x12348001),(16,0x8001ABCD)]:
            self.assertEqual(insert(0x1234ABCD,0xFEDC8001,k),r)
        self.assertEqual(insert(0x11111111,0x1111,0),insert(0x11111111,0x1111,16))

    def test_screen(self):
        used = [(x,y) for x,y,_ in self.panel]
        words = lambda pairs: {v for x,y in pairs for v in (x>>16,x&65535,y>>16,y&65535)}
        self.assertEqual(len(words(used)),48)
        self.assertFalse(words(used) & words((x,y) for x,y,_ in cases(used)))
        with self.assertRaises(ValueError):
            cases((0,y) for y in range(65536))

    def test_order(self):
        for x,y,k in self.panel:
            d,a,b = requests(x,y,k)
            for s in d,a,b:
                self.assertEqual(s.count("SWAP D0"), 2 if k else 0)
            for p,q in ((1,a),(2,b)):
                self.assertIn(f"{p}) bfi w0,w1,#0,#16",q)
                self.assertIn(f"{3-p}) bfi w0,w1,#16,#16",q)
        result = evaluate(self.panel,self.good)
        self.assertEqual((result["direct_pairs"],result["stable_pairs"]),(12,12))

    def test_constant(self):
        for a,b,n in ((1,1,0),(2,2,0),(1,2,12),(2,1,12)):
            r = evaluate(self.panel, [(*case,None,a,b) for case in self.panel])
            self.assertEqual((r["first"],r["reverse"],r["stable"],r["stable_pairs"]),(12,12,n,0))
            self.assertEqual(r["constant_pairs"],n)

    def test_reject(self):
        for text in ("3","01","１",True,1,None,"1 2"):
            self.assertIsNone(parse(text))
        self.assertEqual(parse(" 2 "),2)
        for k in (True,0.0,1,32,-1):
            with self.assertRaises(ValueError):
                insert(1,2,k)
        for rows in (self.good[:-1],self.good[::-1],self.good+self.good[:1],
                     [(*self.panel[0],0,True,2)]+self.good[1:]):
            with self.assertRaises(ValueError):
                evaluate(self.panel,rows)
        a = self.panel[:1]+self.panel[2:3]+self.panel[2:]
        with self.assertRaises(ValueError):
            evaluate(a,[(*case,None,None,None) for case in a])
        r = evaluate(self.panel,[(*case,None,None,None) for case in self.panel])
        self.assertEqual(r["invalid"],48)
