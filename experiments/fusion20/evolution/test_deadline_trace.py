import asyncio
import json
import unittest
from bench_deadline_trace import cases, replay
from deadline_trace import DeadlineTrace


class DeadlineTests(unittest.TestCase):
    def test_paired(self):
        rows = list(cases())
        for flag, expected in [(False, 20), (True, 40)]:
            hits = sum(replay(flag, s, t) == e for s, t, e in rows)
            self.assertEqual(hits, expected)

    def test_first_crossing_at_end_inclusive(self):
        ticks = iter([0, 0, 30_000_000, 61_000_000, 70_000_000])
        t = DeadlineTrace(30, lambda: next(ticks))
        for name in ["commit", "ack", "verify"]:
            t.enter(name)
        r = t.finish()
        self.assertEqual((r["budget_stage"], r["stage"], r["overrun_ms"]),
                         ("commit", "verify", 40))
        self.assertEqual(r["stage_ms"]["ack"], 31)

    def test_freeze_and_copy(self):
        ticks = iter([0, 29_999_999])
        t = DeadlineTrace(30, lambda: next(ticks))
        t.finish()["stage_ms"].clear()
        self.assertEqual(t.finish()["stage_ms"], {"setup": 29})
        self.assertIsNone(t.snapshot()["budget_stage"])
        with self.assertRaises(RuntimeError):
            t.enter("ack")

    def test_invalid_budget_and_stage(self):
        for value in [False, 0, 1.2, 86_400_001]:
            with self.assertRaises(ValueError):
                DeadlineTrace(value)
        t = DeadlineTrace(100)
        with self.assertRaises(ValueError):
            t.enter("private")
        self.assertNotIn("private", json.dumps(t.finish()))

    def test_equal_totals_different_crossing(self):
        a = [("fetch", 20), ("commit", 15), ("fetch", 5), ("ack", 1)]
        b = [("fetch", 5), ("commit", 15), ("fetch", 20), ("ack", 1)]
        self.assertEqual([replay(True, s, 0) for s in [a, b]], ["commit", "fetch"])
        self.assertEqual([replay(False, s, 0) for s in [a, b]], ["ack", "ack"])


class CancellationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_outer_timeout(self):
        t = DeadlineTrace(1)
        async def work():
            try:
                t.enter("fetch")
                await asyncio.Event().wait()
            finally:
                t.finish()
                await asyncio.sleep(0)
        with self.assertRaises(TimeoutError):
            await asyncio.wait_for(work(), .02)
        self.assertEqual(t.snapshot()["budget_stage"], "fetch")

    async def test_external_cancel_survives(self):
        t = DeadlineTrace(30000)
        async def work():
            try:
                t.enter("publish")
                await asyncio.Event().wait()
            finally:
                t.finish()
        task = asyncio.create_task(work())
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertIsNone(t.snapshot()["budget_stage"])
