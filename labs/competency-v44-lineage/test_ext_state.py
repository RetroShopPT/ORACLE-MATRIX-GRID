from itertools import islice
import unittest

from bench_ext_state import measure, vectors
from ext_state import compare, state


class State(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(state(0xABCDFF00, 31), (0xABCD0000, 20))
        self.assertEqual(state(0x00000080, 3), (0xFF80, 8))
        self.assertEqual(state(0xFFFF007F, 15), (0xFFFF007F, 0))

    def test_sx_only(self):
        self.assertEqual(compare(0x12340080, 16, 0xFFFFFF80, 24), ("upper",))

    def test_multiple(self):
        self.assertEqual(compare(0x12340000, 16, 1, 11),
                         ("word", "upper", "X", "N", "Z", "V", "C"))

    def test_bounds(self):
        for v in (None, True, 1.0, -1, 2**32):
            with self.assertRaises(ValueError):
                state(v, 0)
            with self.assertRaises(ValueError):
                compare(0, 0, v, 0)
        for v in (32, -1, False, "0"):
            with self.assertRaises(ValueError):
                compare(0, 0, 0, v)
            with self.assertRaises(ValueError):
                state(0, v)

    def test_complete_ordered(self):
        with self.assertRaises(ValueError):
            measure(islice(vectors(), 4))
        with self.assertRaises(ValueError):
            measure(islice(vectors(), 1, 3))

    def test_all(self):
        self.assertEqual(measure(vectors()), dict(clean=16384, projected_misses=98304,
                                                state_misses=0, localized=114688))
