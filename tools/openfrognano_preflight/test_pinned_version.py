"""Regression cases for actual pinned b13368 Windows output; no GPU required."""
import contextlib
import re
import subprocess
import unittest

from runtime_probe import version_ok, probe
import test_runtime_probe


ACTUAL = "version: 1.2.0-dev (build 13368, commit 7b923e60a)"
CASES = (
    ("observed", ACTUAL+"\nbuilt with Clang 22.1.8 for Windows x86_64\n", True),
    ("crlf", ACTUAL+"\r\n", True),
    ("build", ACTUAL.replace("13368", "13369"), False),
    ("commit", ACTUAL.replace("7b923e60a", "7b923e60b"), False),
    ("semver", ACTUAL.replace("1.2.0-dev", "1.2.1-dev"), False),
    ("truncated", ACTUAL.replace("7b923e60a", "7b923e60"), False),
    ("legacy_wrong", "version: 13368 (abcdef)\n", False),
    ("legacy_bare", "version: 13368\n", False),
    ("legacy_wrong_build", "version: 13367 (abcdef)\n", False),
    ("duplicate", ACTUAL+"\n"+ACTUAL, False),
    ("conflicting", ACTUAL+"\nversion: 13369", False),
    ("case_conflict", ACTUAL+"\nVersion: other", False),
    ("embedded", "not a version: "+ACTUAL, False),
    ("trailing", ACTUAL+" arbitrary", False),
    ("missing", "built with Clang", False),
    ("oversize", ACTUAL+"\n"+"x"*32768, False),
)


def legacy(output):
    rows = re.findall(r"(?m)^\s*version:\s*(\d+)\s*(?:\([^\r\n]*\))?\s*$", output)
    return rows == ["13368"]


class PinnedVersionTests(unittest.TestCase):
    def test_comparison(self):
        baseline = sum(legacy(out)==expected for _,out,expected in CASES)
        candidate = sum(version_ok(out)==expected for _,out,expected in CASES)
        self.assertEqual(candidate, len(CASES))
        self.assertLess(baseline, candidate)
        print(f"pinned version fixtures: baseline={baseline}/{len(CASES)} candidate={candidate}/{len(CASES)}")

    def test_wrong_version_never_enumerates(self):
        fixture = test_runtime_probe.RuntimeProbeTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        for label,out,expected in CASES:
            if expected:
                continue
            calls=[]
            def run(args, **kw):
                calls.append(args[1])
                return subprocess.CompletedProcess(args,0,out)
            with self.subTest(label=label), self.assertRaises(ValueError):
                probe(fixture.runtime,lambda:True,contextlib.nullcontext,run)
            self.assertEqual(calls,["--version"])

    def test_revision_and_type_guard(self):
        self.assertFalse(version_ok(ACTUAL, 13369))
        self.assertFalse(version_ok(None))


if __name__=="__main__":
    unittest.main()
