"""Bounded in-process suspension of the existing pinned verifier.

Retains open handles/hash state only within one owned experimental profile.
No persistent receipt is trusted, no new coordinator, no work while blocked.
Explicit pause or ownership conflict is terminal. Crashes restart verification.
"""
from pathlib import Path
import time

from checkpoint_stage import plain
from resumable_runtime import must_allow
from runtime_probe import inventory
from stage_runtime import PINS


class CooperativeGate:
    def __init__(self, allowed, stop, seconds, wait_limit=105, interval=1,
                 clock=time.monotonic, sleep=time.sleep):
        if min(seconds, wait_limit, interval) <= 0:
            raise ValueError("positive bounds required")
        self.allowed, self.stop = allowed, stop
        self.clock, self.sleep = clock, sleep
        self.deadline = clock()+seconds
        self.wait_limit, self.interval = wait_limit, interval
        self.suspensions = 0
        self.wait_seconds = 0.0

    def __call__(self):
        if self.stop() or self.clock() >= self.deadline:
            return False
        if self.allowed():
            return not self.stop() and self.clock() < self.deadline
        self.suspensions += 1
        start = self.clock()
        end = min(self.deadline, start+self.wait_limit)
        try:
            while not self.stop() and self.clock() < end:
                self.sleep(min(self.interval, end-self.clock()))
                if self.stop() or self.clock() >= end:
                    return False
                if self.allowed():
                    return not self.stop() and self.clock() < end
            return False
        finally:
            self.wait_seconds += self.clock()-start


def snapshot(profile, pins, allowed):
    """Detect ordinary concurrent file/tree changes; not hostile local writers."""
    profile = Path(profile)
    result = {}
    def add(path, directory=False):
        must_allow(allowed)
        plain(path, directory=directory)
        st = path.lstat()
        result[path.relative_to(profile).as_posix()] = (
            st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino, st.st_dev,
            st.st_mode, getattr(st, "st_file_attributes", 0))
    def visit(path):
        add(path, True)
        for child in path.iterdir():
            must_allow(allowed)
            if child.is_symlink():
                raise ValueError("unexpected symlink")
            if child.is_dir():
                visit(child)
            else:
                add(child)
    for pin in pins:
        add(profile/pin.name)
    visit(profile/"runtime-b13368")
    return result


def verify_cooperatively(profile, gate, pins=PINS):
    before = snapshot(profile, pins, gate)
    result = inventory(profile, gate, pins)
    if snapshot(profile, pins, gate) != before:
        raise ValueError("runtime or source changed during verification")
    return result
