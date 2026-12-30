"""Reproduce the existing error envelope with and without stage timings."""
import asyncio
import json
import unittest
from stage_trace import StageTrace


async def replay(fail_at, trace, *, budget=30, stall=False):
    async def work():
        try:
            for index, name in enumerate(StageTrace.stages):
                if trace is not None:
                    trace.enter(name)
                if index == fail_at:
                    if stall:
                        await asyncio.Event().wait()
                    raise TimeoutError("synthetic detail must stay private")
            return {"status": "pass"}
        finally:
            await asyncio.sleep(0)
    try:
        return await asyncio.wait_for(work(), budget)
    except Exception as exc:
        result = dict(status="failed", error=type(exc).__name__)
        if trace is not None:
            result.update(trace.snapshot())
        return result


class TimingTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_path(self):
        for i, stage in enumerate(StageTrace.stages):
            baseline = await replay(i, None)
            candidate = await replay(i, StageTrace())
            self.assertEqual(baseline, {"status": "failed", "error": "TimeoutError"})
            self.assertEqual(baseline, {k: candidate[k] for k in baseline})
            self.assertEqual(candidate["stage"], stage)
            self.assertNotIn("synthetic", json.dumps(candidate))
            self.assertLess(len(json.dumps(candidate)), 512)

    async def test_outer_deadline(self):
        result = await replay(6, StageTrace(), budget=.02, stall=True)
        self.assertEqual((result["stage"], result["error"]), ("fetch", "TimeoutError"))

    async def test_external_cancel(self):
        job = asyncio.create_task(replay(0, StageTrace(), stall=True))
        await asyncio.sleep(0)
        job.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await job

    async def test_success_unchanged(self):
        self.assertEqual(await replay(None, StageTrace()), await replay(None, None))

    def test_accumulation_and_snapshot(self):
        ticks = iter([0, 1, 4, 9, 16, 25])
        t = StageTrace(lambda: next(ticks) * 1000000)
        t.enter("fetch")
        t.enter("ack")
        t.enter("fetch")
        first = t.snapshot()
        self.assertEqual(t.snapshot()["stage_ms"]["fetch"], 19)
        self.assertEqual(first, dict(stage="fetch", elapsed_ms=16,
                                    stage_ms={"setup": 1, "fetch": 10, "ack": 5}))

    def test_reject_arbitrary_labels(self):
        t = StageTrace()
        for bad in ["", "not-a-stage", None, 1, []]:
            with self.assertRaises(ValueError):
                t.enter(bad)
