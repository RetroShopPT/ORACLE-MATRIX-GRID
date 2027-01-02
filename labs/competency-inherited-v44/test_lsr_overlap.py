import unittest
from random import Random

from lsr_overlap import replay


class Overlap(unittest.TestCase):
    def setUp(self):
        self.rows = [(7, 140, 217.1, "deferred", "checked")]
        self.runs = [(390, 40)]

    def check(self, **kw):
        return replay(7, 1, self.rows, [(i, *r) for i,r in enumerate(self.runs)], **kw)[0]

    def test_existing(self):
        self.assertEqual(self.check(), (0, 0))
        self.assertEqual(self.check(after=True), (0, 0))
        self.assertEqual(self.check(after=True, budget=60), (12, 12))

    def test_worker_starts_later(self):
        self.runs = [(320, 70)]
        self.assertEqual(self.check(after=True, budget=60), (12, 0))

    def test_touch_and_cross(self):
        for end, clear in [(320, 1), (319.99, 0)]:
            self.runs = [(end, 40)]
            self.assertEqual(self.check(after=True, budget=60), (12, clear))

    def test_missing_or_invalid(self):
        for arg in [[], [(7,140,None,"deferred","checked")],
                    [(7,140,214,"deferred","checked")],
                    [(7,140,217,"deferred",None)],
                    [(8,140,217,"deferred","checked")]]:
            self.rows = arg
            with self.assertRaises(ValueError):
                self.check()
        self.setUp()
        for arg in [[], [(299,10)], [(300,0)], [(300,True)], [(300,3),(300,4)],
                    [(float("nan"),40)], [(400,float("inf"))]]:
            self.runs = arg
            with self.assertRaises(ValueError):
                self.check()

    def test_integer_ms_reference(self):
        rng = Random(71)
        for _ in range(5000):
            write = rng.randrange(215000, 240000)
            end = rng.randrange(300000, 400000)
            length = rng.randrange(1000, 180000)
            budget = rng.randrange(30, 101)
            self.rows = [(7,140,write/1000,"deferred","deferred")]
            self.runs = [(end/1000,length/1000)]
            starts = [s for s in range(0,300000,1000)
                      if s - write >= 1000 and 300000-s >= 1000*(budget+10)]
            free = sum(max(s,end-length-1000) >= min(s+budget*1000,end+1000)
                       for s in starts)
            self.assertEqual(self.check(after=True,budget=budget),(len(starts),free))

    def test_gap(self):
        with self.assertRaises(ValueError):
            replay(7, 1, self.rows, [(11,150,40),(13,350,90)])

    def test_two_slots(self):
        rows = self.rows + [(8, 41, 118, "deferred", "deferred")]
        self.assertEqual(replay(7, 2, rows, [(1,605,30)]), [(0,0),(37,22)])
