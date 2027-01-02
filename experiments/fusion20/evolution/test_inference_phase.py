"""Inject faults in a synchronous guard. No real request, lock or file."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
from urllib.error import HTTPError, URLError
import unittest


class Refused(Exception):
    pass


CASES = {
    "existing": ("before_execute", "other"),
    "acquire": ("before_execute", "os_error"),
    "timeout": ("execute", "timeout"),
    "network": ("execute", "transport"),
    "wrapped": ("execute", "timeout"),
    "http": ("execute", "http_503"),
    "bad_http": ("execute", "http_other"),
    "decode": ("execute", "invalid_json"),
    "no_idle_budget": ("after_execute", "other"),
    "idle_timeout": ("idle_unconfirmed", "other"),
    "idle_error": ("idle_check", "os_error"),
    "release": ("after_idle", "os_error"),
}


def trial(case, observer=None, sink=None):
    calls, events = [], []
    root, answer = object(), object()
    error = {
        "existing": Refused("recovery_required"),
        "acquire": OSError("fixture-only"),
        "timeout": TimeoutError("fixture-only"),
        "network": URLError("fixture-only"),
        "wrapped": URLError(TimeoutError("fixture-only")),
        "http": HTTPError("fixture-only", 503, "fixture-only", {}, BytesIO()),
        "bad_http": HTTPError("fixture-only", 404, "fixture-only", {}, BytesIO()),
        "decode": json.JSONDecodeError("fixture-only", "fixture-only", 0),
        "no_idle_budget": Refused("recovery_required"),
        "idle_timeout": Refused("recovery_required"),
        "idle_error": OSError("fixture-only"),
        "release": OSError("fixture-only"),
    }.get(case)

    def ready():
        calls.append("ready")
        return True

    def execute(timeout):
        calls.append(("execute", timeout))
        if case in ("timeout", "network", "wrapped", "http", "bad_http", "decode"):
            raise error
        return answer

    def idle():
        calls.append("idle")
        if case == "idle_error":
            raise error
        return case != "idle_timeout" and calls.count("idle") == 2

    def guard(path, execute, ready, idle, *, wait, budget):
        calls.append((path is root, wait, budget))
        if case in ("existing", "acquire"):
            raise error
        if not ready():
            raise AssertionError
        value = execute(12.5)
        if case == "no_idle_budget" or not (idle() or idle()):
            raise error
        if case == "release":
            raise error
        return value

    try:
        if observer is None:
            result = guard(root, execute, ready, idle, wait=7, budget=31)
        else:
            result = observer(guard, root, execute, ready, idle,
                              sink=events.append if sink is None else sink,
                              wait=7, budget=31)
    except Exception as exc:
        if exc is not error:
            raise
        terminal = type(exc).__name__
    else:
        if error is not None or result is not answer:
            raise AssertionError("changed outcome")
        terminal = "returned"
    return calls, terminal, events


def measure(observer):
    exact = 0
    for case, expected in CASES.items():
        events = trial(case, observer)[2]
        if len(events) == 1 and (events[0]["phase"], events[0]["failure"]) == expected:
            exact += 1
    return exact


class InferencePhaseTests(unittest.TestCase):
    def test_paired_faults(self):
        from inference_phase import observe
        self.assertEqual(measure(None), 0)
        self.assertEqual(measure(observe), len(CASES))
        for case in CASES:
            with self.subTest(case=case):
                calls, terminal, events = trial(case, observe)
                self.assertEqual((calls, terminal), trial(case)[:2])
                self.assertEqual(len(events), 1)
                row = events[0]
                self.assertEqual(set(row), {"phase", "failure", "idle_checks", "elapsed_ms"})
                self.assertNotIn("fixture-only", json.dumps(row))
                self.assertEqual(row["idle_checks"], calls.count("idle"))
                self.assertGreaterEqual(row["elapsed_ms"], 0)

    def test_success_and_retrying_idle(self):
        from inference_phase import observe
        result = trial("ok", observe)
        self.assertEqual(result, trial("ok"))
        self.assertEqual(result[0].count("idle"), 2)
        self.assertEqual(result[2], [])

    def test_broken_sink_does_not_replace_error(self):
        from inference_phase import observe

        def broken(row):
            raise RuntimeError("sink unavailable")

        for case in CASES:
            self.assertEqual(trial(case, observe, broken), trial(case))

    def test_preserve_failure_without_reading_message(self):
        from inference_phase import observe

        class Opaque(Exception):
            def __str__(self):
                raise AssertionError("exception formatted")

        error = Opaque()
        events = []

        def guard(*args):
            raise error

        with self.assertRaises(Opaque) as caught:
            observe(guard, None, None, None, None, sink=events.append)
        self.assertIs(caught.exception, error)
        self.assertEqual(events[0]["failure"], "other")

    def test_no_second_truth_test(self):
        from inference_phase import observe
        events, calls = [], []

        class Unknown:
            def __bool__(self):
                calls.append(1)
                return False

        def guard(path, execute, ready, idle):
            execute(timeout=1)
            if not idle():
                raise Refused()

        with self.assertRaises(Refused):
            observe(guard, None, lambda timeout: None, None, Unknown, sink=events.append)
        self.assertEqual(calls, [1])
        self.assertEqual(events[0]["phase"], "idle_unknown")

    def test_same_terminal_errors_different_phases(self):
        from inference_phase import observe
        for group in (("existing", "no_idle_budget", "idle_timeout"),
                      ("acquire", "idle_error", "release")):
            self.assertEqual(len({trial(case)[1] for case in group}), 1)
            phases = {trial(case, observe)[2][0]["phase"] for case in group}
            self.assertEqual(len(phases), 3)

    def test_independent_invocations(self):
        from inference_phase import observe
        with ThreadPoolExecutor(max_workers=3) as pool:
            outcomes = list(pool.map(lambda case: trial(case, observe), CASES))
        for expected, (_, _, events) in zip(CASES.values(), outcomes):
            self.assertEqual((events[0]["phase"], events[0]["failure"]), expected)
