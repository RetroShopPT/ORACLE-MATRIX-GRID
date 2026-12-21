import unittest
from threading import Barrier
from fusion20 import batch, windows_lookup


def answer(q):
    return dict(answer=q, complete=True, generation_performed=False)


class Tests(unittest.TestCase):
    def run_batch(self, keys, lookup=answer, **kw):
        return batch(keys, allowed=lambda: True, lookup=lookup, **kw)

    def test_duplicates(self):
        calls = []
        def check(q):
            calls.append(q)
            return answer(q)
        rows = self.run_batch(["b", "a", "b"], check)
        self.assertEqual(calls, ["b", "a"])
        self.assertEqual([r["answer"] for r in rows], ["b", "a", "b"])
        self.assertIsNot(rows[0], rows[2])
        self.run_batch(["b"], check)
        self.assertEqual(len(calls), 3)

    def test_parallel(self):
        barrier = Barrier(2, timeout=3)
        def lookup(q):
            barrier.wait()
            return answer(q)
        rows = self.run_batch(["a", "b"], lookup, workers=2)
        self.assertEqual([r["answer"] for r in rows], ["a", "b"])

    def test_pause(self):
        calls = []
        for state in (False, None, 1):
            self.assertEqual(batch(["q"], allowed=lambda: state, lookup=calls.append),
                             [{"status": "deferred"}])
        self.assertFalse(calls)

    def test_errors(self):
        def lookup(q):
            if q == "a":
                raise ValueError("sensitive")
            return answer(q)
        self.assertEqual(self.run_batch(["a", "b"], lookup),
                         [{"status": "error"}, {"status": "answered", "answer": "b"}])

    def test_unverified(self):
        for row in (None, {}, dict(answer("a"), complete=False),
                    dict(answer("a"), generation_performed=True), answer(" ")):
            self.assertEqual(self.run_batch(["a"], lambda q: row), [{"status": "unresolved"}])

    def test_limits(self):
        for keys in ([], "a", [None], [" "], ["a"]*33, ["a"*201]):
            with self.assertRaises(ValueError):
                self.run_batch(keys)
        with self.assertRaises(ValueError):
            self.run_batch(["a"], workers=3)


def benchmark():
    keys = ["O que significa a flag X no 68000?", "M68K DIVS.W src=0xFFFD dst=7",
            "68000 DIVU.W src=2 dst=8", "68000 DIVU.W src=65536 dst=42"] * 8
    calls = []
    def lookup(q):
        calls.append(q)
        return windows_lookup(q)
    baseline = [batch([q], allowed=lambda: True, lookup=lookup)[0] for q in keys]
    before = len(calls)
    calls.clear()
    rows = batch(keys, allowed=lambda: True, lookup=lookup, workers=2)
    if (before != 32 or len(calls) != 4 or rows != baseline
            or "DST=0x0001FFFE" not in rows[1]["answer"]
            or "DST=0x00000004" not in rows[2]["answer"]):
        raise AssertionError("batch mismatch")
    if [r["status"] for r in rows] != (["answered"]*3 + ["unresolved"])*8:
        raise AssertionError("unexpected coverage")
    print("lookups", before, len(calls), "identical rows", len(rows))


if __name__ == "__main__":
    import sys
    if "--windows" in sys.argv:
        benchmark()
    else:
        unittest.main()
