import copy
import unittest
from ext_refresh import FAMILY, PATTERN, candidates, project, refresh
from lineage_panel import digest


def question(op, x, unused=0):
    assert op == 4
    a = int.from_bytes(bytes([x % 256]), "big", signed=True)
    return dict(prompt=f"MC68000: EXT.W D0 with D0={x}. Low word unsigned?",
                answer=str(a % 65536))


def key(r):
    if 'ordinary' in r:
        return 'm68k', 'other', r['ordinary']
    return ('m68k', FAMILY, 'low word unsigned', int(PATTERN.fullmatch(r['prompt'])[1]) % 256)


def source(offset):
    return {s: [dict(ordinary=offset+i, split=s) for i in indices]
            for s, indices in [('train', range(80)), ('validation', range(80, 90)),
                               ('test', range(90, 100))]}


class Refresh(unittest.TestCase):
    def setUp(self):
        self.p = [question(4, 0xabcdef00 + x) for x in range(124, 134)]
        self.p += [dict(ordinary=i) for i in range(90)]
        self.b = [source(100), source(200)]
        self.c = [dict(ordinary=i) for i in range(300, 500)]
        self.q = question

    def audit(self, manifest=None):
        return refresh(self.p, self.b, manifest=manifest or list(map(digest, self.b)),
                       controls=self.c, operand_key=key, question=self.q, expected=digest(self.p))

    def test_all_bytes(self):
        for high in (0, 0x11aabb00, 0xffffff00):
            for b in range(256):
                x = high+b
                ys = list(candidates(x))
                self.assertEqual(len(ys), 127)
                self.assertEqual(set(ys), set(range(x//128*128, x//128*128+128))-{x})
                self.assertEqual((ys[0]^x).bit_count(), 1)

    def test_repair(self):
        for part in self.b[0]:
            self.b[0][part][0] = dict(question(4, 127), split=part)
        self.b[1]['train'][0] = dict(question(4, 128), split='train')
        before = copy.deepcopy(self.p)
        out, meta = self.audit()
        self.assertEqual(before, self.p)
        self.assertEqual(meta['changed'], [3, 4])
        self.assertEqual(meta['retained'], 98)
        self.assertEqual(len(meta['overlap']), 4)
        self.assertEqual(meta['overlap'][-1], (1, 'train', 4))
        self.assertEqual(len(set(map(key, out))), 100)
        self.assertEqual([i for i in range(100) if self.p[i]!=out[i]], [3, 4])
        self.assertLess(int(out[3]['answer']), 128)
        self.assertGreaterEqual(int(out[4]['answer']), 65408)
        self.assertEqual(self.audit(), (out, meta))
        self.assertFalse(meta['admitted'])

    def test_exhausted(self):
        for i in range(128):
            self.b[i//80]['train'][i%80] = dict(question(4, i), split='train')
        self.assertRaises(ValueError, self.audit)

    def test_wrong_high_bits(self):
        self.b[0]['test'][0] = dict(question(4, 128), split='test')
        self.q = lambda op, y, z: question(4, y^256)
        self.assertRaises(ValueError, self.audit)

    def test_order(self):
        pins = list(map(digest, self.b))
        self.b.reverse()
        self.assertRaises(ValueError, self.audit, pins)

    def test_other_collision(self):
        self.b[1]['train'][0]['ordinary'] = 1
        self.assertRaises(ValueError, self.audit)

    def test_bounds(self):
        for x in (False, -1, 2**32):
            self.assertRaises(ValueError, candidates, x)
        self.assertRaises(ValueError, project, question(4, 2**32), key)

    def test_unchanged(self):
        self.assertEqual(self.audit()[0], self.p)
