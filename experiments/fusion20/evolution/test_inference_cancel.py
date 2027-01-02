"""Cancellation at guard boundaries. Only in-memory synthetic state."""
import asyncio
from concurrent.futures import Future, CancelledError as ThreadCancelled
import json
import unittest

from inference_phase import observe
from test_inference_phase import CASES, measure

# (injection site, expected last boundary, idle checks, marker retained)
SITES = (
    ("admission", "before_execute", 0, False),
    ("ready", "before_execute", 0, False),
    ("reserved", "before_execute", 0, True),
    ("execute", "execute", 0, True),
    ("answered", "after_execute", 0, True),
    ("idle", "idle_check", 1, True),
    ("backoff", "idle_unconfirmed", 1, True),
    ("retry", "idle_check", 2, True),
    ("release", "after_idle", 2, True),
    ("released", "after_idle", 2, False),
)
KINDS = (asyncio.CancelledError, ThreadCancelled)


def simulate(site, kind, observer, sink=None):
    calls, events = [], []
    marker = False
    error = kind("synthetic-private-detail")
    answer = object()

    def hit(where):
        calls.append(where)
        if where == site:
            raise error

    def ready():
        hit("ready")
        return True

    def execute(timeout):
        hit("execute")
        return answer

    def idle():
        if "idle" not in calls:
            hit("idle")
            return False
        hit("retry")
        return True

    def guard(root, execute, ready, idle):
        nonlocal marker
        hit("admission")
        if not ready():
            raise AssertionError
        marker = True
        hit("reserved")
        result = execute(timeout=17)
        hit("answered")
        if not idle():
            hit("backoff")
            if not idle():
                raise AssertionError
        hit("release")
        marker = False
        hit("released")
        return result

    try:
        if observer is None:
            result = guard(None, execute, ready, idle)
        else:
            result = observer(guard, None, execute, ready, idle,
                              sink=events.append if sink is None else sink)
    except BaseException as exc:
        if exc is not error:
            raise
        return calls, marker, events
    if site is not None or result is not answer:
        raise AssertionError("unexpected return")
    return calls, marker, events


def score():
    exact = records = preserved = 0
    for kind in KINDS:
        for site, phase, count, retained in SITES:
            calls, marker, events = simulate(site, kind, observe)
            preserved += ((calls, marker) == simulate(site, kind, None)[:2]
                          and marker is retained)
            records += len(events)
            exact += (len(events) == 1 and events[0]["phase"] == phase
                      and events[0]["failure"] == "cancelled"
                      and events[0]["idle_checks"] == count)
    return dict(cases=len(KINDS) * len(SITES), records=records, exact=exact,
                preserved=preserved, previous_faults=measure(observe))


class CancellationTests(unittest.TestCase):
    def test_paired_coverage(self):
        n = len(SITES) * len(KINDS)
        self.assertEqual(score(), dict(cases=n, records=n, exact=n, preserved=n,
                                       previous_faults=len(CASES)))

    def test_private_and_single_event(self):
        for kind in KINDS:
            for site, phase, count, retained in SITES:
                with self.subTest(kind=kind, site=site):
                    _, marker, events = simulate(site, kind, observe)
                    self.assertIs(marker, retained)
                    self.assertEqual(len(events), 1)
                    row = events[0]
                    self.assertEqual(set(row), {"phase", "idle_checks", "failure", "elapsed_ms"})
                    self.assertEqual((row["phase"], row["idle_checks"]), (phase, count))
                    self.assertEqual(row["failure"], "cancelled")
                    self.assertNotIn("synthetic-private-detail", json.dumps(row))

    def test_sink_failure_preserves_cancellation(self):
        def broken(row):
            raise OSError("synthetic unavailable sink")
        for kind in KINDS:
            for site, *_ in SITES:
                self.assertEqual(simulate(site, kind, observe, broken),
                                 simulate(site, kind, None))

    def test_sink_cancellation_during_cancellation(self):
        def cancelled(row):
            raise asyncio.CancelledError("second cancellation")
        for kind in KINDS:
            self.assertEqual(simulate("execute", kind, observe, cancelled),
                             simulate("execute", kind, None))

    def test_independent_async_sink_cancellation_propagates(self):
        def cancelled(row):
            raise asyncio.CancelledError
        with self.assertRaises(asyncio.CancelledError):
            simulate("execute", TimeoutError, observe, cancelled)

    def test_success_and_process_control(self):
        self.assertEqual(simulate(None, ThreadCancelled, observe),
                         simulate(None, ThreadCancelled, None))
        for kind in (KeyboardInterrupt, SystemExit, GeneratorExit):
            self.assertEqual(simulate("execute", kind, observe),
                             simulate("execute", kind, None))

    def test_cancelled_futures(self):
        async def run():
            for future, kind in ((asyncio.get_running_loop().create_future(), KINDS[0]),
                                 (Future(), KINDS[1])):
                future.cancel()
                events = []
                with self.assertRaises(kind):
                    observe(lambda root, run, ready, idle: run(), None,
                            future.result, None, None, sink=events.append)
                self.assertTrue(future.cancelled())
                self.assertEqual([(r["phase"], r["failure"]) for r in events],
                                 [("execute", "cancelled")])
        asyncio.run(run())


if __name__ == "__main__":
    print(json.dumps(score(), sort_keys=True))
