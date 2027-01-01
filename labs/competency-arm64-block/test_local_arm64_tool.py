"""Synthetic local-first contract, with no network or private input."""
import json
import unittest
from unittest.mock import patch
import local_arm64_tool as tool
from block import prompt
from exact_arm64_block_route import answer


def wire(rows):
    return json.dumps({"tool": tool.TOOL, "args": {"cases": rows}},
                      separators=(",", ":")).encode()


class LocalToolTests(unittest.TestCase):
    def test_exact_and_order(self):
        rows = [[0xffffffff, 2], [0, 0], [1, 2], [0xffffffff, 0], [1, 2]]
        expected = [int(answer(prompt(*row))) for row in rows]
        result = tool.dispatch(wire(rows), lambda: True)
        self.assertEqual(result, {"tool": tool.TOOL, "source": "deterministic",
                                  "results": expected})
        self.assertEqual(expected, [3, 0, 1, 0xffffffff, 1])

    def test_invalid_fails_before_gate_and_calculation(self):
        bad = [
            b"", b"{}", b"null", b"[]", b"\xff", b" "*tool.MAX_BYTES+b"1",
            wire([]), wire([[1, 2]]*(tool.MAX_CASES+1)), wire([[1, 2, 3]]), wire([[1, 2], [3, True]]),
            wire([[1]]), wire([[True, 1]]), wire([[1.0, 1]]),
            wire([[-1, 1]]), wire([[2**32, 1]]), wire([["1", 1]]),
            wire([["/tmp/test", 1]]), wire([[1, None]]),
            wire([[1, 2]]).replace(b'1,2',b'NaN,2'),
            wire([[1, 2]]).replace(b'1,2',b'1e2,2'),
            wire([[1, 2]]).replace(b'1,2',b'12345678901234567890,2'),
            wire([[1, 2]]).replace(b'1,2',b'-0,2'),
            wire([[1, 2]]).replace(b'"cases":',b'"cases":[],"cases":'),
            wire([[1, 2]]).replace(b'"tool":',b'"tool":"other","tool":'),
            wire([[1, 2]]).replace(b'"tool":',b'"\\u0074ool":"other","tool":'),
            wire([[1, 2]]).replace(b'"args":',b'"command":"synthetic","args":'),
            wire([[1, 2]]).replace(b'"cases":',b'"path":"synthetic","cases":'),
            wire([[1, 2]]).replace(tool.TOOL.encode(), b"shell.exec"),
            b"["*3000+b"]"*3000, bytearray(wire([[1, 2]])),
            wire([[1, 2]])+b" trailing",
        ]
        for raw in bad:
            with self.subTest(index=bad.index(raw)), patch.object(tool,"solve") as solve:
                calls=[]
                with self.assertRaises(tool.InvalidRequest) as cm:
                    tool.dispatch(raw, lambda: calls.append(True))
                self.assertEqual(calls, [])
                solve.assert_not_called()
                self.assertNotIn("synthetic", str(cm.exception))

    def test_denial_and_gate_exception(self):
        def broken():
            raise RuntimeError("synthetic-private-marker")
        for allowed in (None, lambda: False, lambda: 1, lambda: None, broken):
            with self.subTest(allowed=allowed), patch.object(tool,"solve") as solve:
                with self.assertRaises(tool.Deferred) as cm:
                    tool.dispatch(wire([[1, 2]]), allowed)
                solve.assert_not_called()
                self.assertNotIn("synthetic-private-marker", str(cm.exception))

    def test_gate_lost_before_return(self):
        admitted=iter([True,False])
        with self.assertRaises(tool.Deferred):
            tool.dispatch(wire([[1, 2], [3, 4]]), lambda: next(admitted))

    def test_batch_bound_and_source(self):
        rows=[[0xffffffff, i] for i in range(tool.MAX_CASES)]
        raw=wire(rows)
        self.assertLessEqual(len(raw),tool.MAX_BYTES)
        result=tool.dispatch(raw,lambda:True)
        self.assertEqual(len(result["results"]),tool.MAX_CASES)
        self.assertEqual(result["source"],"deterministic")
        self.assertEqual(result["results"],[int(answer(prompt(*row))) for row in rows])


if __name__=="__main__":
    unittest.main()
