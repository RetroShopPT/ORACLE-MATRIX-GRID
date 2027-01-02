import unittest
from move_word import diagnose, screen, measure
from v45_semantic_audit import execution


def vectors():
    for i in range(65536):
        x = i << 16 | (i ^ 0x55aa)
        y = (i ^ 0x1234) << 16 | ((i*257 + 19) & 65535)
        reg = execution("MOVE.W D1,D0", x, y)[1]
        yield x, y, reg, (i & 16) | (8 if reg & 32768 else 0 if reg & 65535 else 4)


class MoveWord(unittest.TestCase):
    def test_strict(self):
        for v in [-1, 2**32, None, False, "1", 1.0]:
            for args in ((v,0,0), (0,v,0), (0,0,v)):
                with self.assertRaises(ValueError):
                    diagnose(*args)

    def test_edges(self):
        for h in (0, 0xffff, 0x8000, 1):
            for l in (0, 0xffff, 0x8000, 1):
                self.assertEqual(diagnose(h*65536+11, 0xffff0000+l, h*65536+l), ())

    def test_roles(self):
        src = [(1<<16, 2), (3<<16, 4)]
        dst = [(65537,65538), (1<<16,4), (1<<16,6), (0,2), (2<<16,1)]
        self.assertEqual(screen(src,dst),dict(pair=1,recombined=1,preserve=1,insert=1,neither=1))

    def test_both(self):
        self.assertEqual(diagnose(0,0,0xffffffff), ("preserve","insert"))

    def test_fixture(self):
        self.assertEqual(measure(vectors()),dict(clean=65536,exact_detected=196608,localized=196608))

    def test_reject(self):
        row = next(vectors())
        for data in ([], [row], [row,row], [(row[0], row[1], 0, row[3])],
                     [(row[0], row[1], row[2], 32)]):
            with self.assertRaises(ValueError):
                measure(data)

    def test_sign_groups(self):
        from move_word import panel
        excluded = [(109<<16, 0), (0, 32768 + 276)]
        groups = panel(excluded)
        self.assertEqual(len(groups), 6)
        self.assertEqual(screen(excluded, sum(groups, ())), {"neither":24})
        self.assertEqual(len(set(sum(groups, ()))),24)
        self.assertNotEqual(groups[0][0][0] >> 16, 109)
        self.assertNotEqual(groups[0][0][1] % 32768, 276)
        for group in groups:
            a,b,c,d = [execution("MOVE.W D1,D0", x, y)[1] for x,y in group]
            self.assertEqual((a^b,a^c,a^d), (32768,2**31,2**31+32768))

    def test_exhaustion(self):
        from move_word import panel
        with self.assertRaises(ValueError):
            panel((0, i) for i in range(32768))
        for bad in [0, True, 65]:
            with self.assertRaises(ValueError):
                panel([],bad)
