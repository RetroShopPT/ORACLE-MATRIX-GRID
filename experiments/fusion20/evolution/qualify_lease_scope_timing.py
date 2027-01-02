"""Synthetic, independent native-lock qualification; never uses active locks."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import statistics
import queue
import threading
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from lease_scope_timing import TimedScope


@contextlib.contextmanager
def native(path):
    with path.open("r+b") as f:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            f.seek(0)
            if os.name == "nt":
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)


def attempt(path, timed, body_error=False):
    manager = native(path)
    scope = TimedScope(manager) if timed else None
    clock_start = perf_counter_ns()
    body_start = body_end = None
    try:
        with scope if timed else manager:
            body_start = perf_counter_ns()
            body_end = perf_counter_ns()
            if body_error:
                raise ValueError("synthetic body")
        status = "success"
    except OSError:
        status = "busy"
    except ValueError:
        status = "body_error"
    elapsed = perf_counter_ns() - clock_start
    result = scope.result if timed else None
    if result:
        if status == "busy":
            assert result.status == "enter_error" and result.body_ns is None
            assert result.scope_upper_ns is None
        else:
            assert result.status == "exit_returned"
            assert result.body_raised == body_error
            assert 0 <= body_end - body_start <= result.body_ns
            assert result.enter_ns + result.body_ns + result.exit_ns == result.scope_upper_ns
            assert result.scope_upper_ns <= elapsed
    return status, elapsed, result


def percentile(values, p):
    s = sorted(values)
    return s[(len(s) * p + 99) // 100 - 1]


def read_line(stream, timeout=5):
    result = queue.Queue(maxsize=1)
    def read():
        result.put(stream.readline())
    threading.Thread(target=read, daemon=True).start()
    try:
        return result.get(timeout=timeout).strip()
    except queue.Empty as exc:
        raise TimeoutError("synthetic holder handshake") from exc


def qualify():
    with tempfile.TemporaryDirectory(prefix="scope-qualification-",
                                     dir=Path(__file__).resolve().parent) as directory:
        path = Path(directory) / "synthetic.lock"
        path.write_bytes(b"synthetic-only")
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        with subprocess.Popen([sys.executable, "-B", __file__, "--holder", str(path)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as child:
            try:
                assert read_line(child.stdout) == "READY"
                occupied = [attempt(path, t) for t in (False, True)]
                assert [x[0] for x in occupied] == ["busy", "busy"]
                child.stdin.write("RELEASE\n")
                child.stdin.flush()
                assert read_line(child.stdout) == "RELEASED"
                assert child.wait(timeout=5) == 0
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=5)
        recovered = [attempt(path, t) for t in (False, True)]
        failed = [attempt(path, t, True) for t in (False, True)]
        again = [attempt(path, t) for t in (False, True)]
        assert [x[0] for x in recovered + failed + again] == [
            "success", "success", "body_error", "body_error", "success", "success"]
        elapsed = {False: [], True: []}
        for i in range(200):
            for t in (False, True) if i % 2 == 0 else (True, False):
                status, ns, result = attempt(path, t)
                assert status == "success"
                elapsed[t].append(ns)
        assert before == hashlib.sha256(path.read_bytes()).hexdigest()
        return {
            "platform": sys.platform, "python": sys.version.split()[0],
            "scope": "synthetic native OS lock only",
            "scenarios": 4,
            "baseline_outcomes_correct": 4, "candidate_outcomes_correct": 4,
            "baseline_phase_observations": 0, "candidate_phase_observations": 4,
            "lock_bytes_unchanged": True, "reacquired_after_body_exception": True,
            "benchmark_pairs": 200,
            "baseline_ns": {"p50": int(statistics.median(elapsed[False])),
                            "p95": percentile(elapsed[False], 95)},
            "candidate_ns": {"p50": int(statistics.median(elapsed[True])),
                             "p95": percentile(elapsed[True], 95)},
            "production_lock_used": False, "actual_ownership_proven": False,
        }


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--holder":
        with native(Path(sys.argv[2])):
            print("READY", flush=True)
            assert sys.stdin.readline().strip() == "RELEASE"
        print("RELEASED", flush=True)
    else:
        print(json.dumps(qualify(), sort_keys=True), flush=True)
