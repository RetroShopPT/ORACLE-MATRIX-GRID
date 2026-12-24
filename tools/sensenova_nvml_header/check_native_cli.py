"""Model-free loader/argument smoke test for the pinned SenseNova native CLI.

No request, model, projector, network, GPU workload or production service is used.
The native source must be inspected before this probe is run on a new revision.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

CASES = (
    ("long_help", ("--help",), 0, "stdout"),
    ("short_help", ("-h",), 0, "stdout"),
    ("help_precedes_argument_validation", ("invalid", "invalid", "invalid", "--help"), 0, "stdout"),
    ("no_arguments", (), 2, "stderr"),
    ("too_many_arguments", ("invalid", "invalid", "invalid"), 2, "stderr"),
)
USAGE = b"Usage: sensenova-decision-infer MODEL.gguf [MMPROJ.gguf]"


def probe(executable, runtime_bin, *, runner=subprocess.run, clock=time.monotonic):
    executable = Path(executable).resolve()
    runtime_bin = Path(runtime_bin).resolve()
    if not executable.is_file() or not runtime_bin.is_dir():
        raise FileNotFoundError("executable or runtime directory missing")
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join((str(runtime_bin), str(executable.parent), env.get("PATH", "")))
    rows = []
    for name, args, expected_rc, stream in CASES:
        started = clock()
        try:
            result = runner([str(executable), *args], input=b"", capture_output=True,
                            env=env, timeout=20, check=False)
            output = getattr(result, stream)
            other = result.stderr if stream == "stdout" else result.stdout
            passed = result.returncode == expected_rc and USAGE in output and not other
            row = {"case": name, "expected_rc": expected_rc, "actual_rc": result.returncode,
                   "usage_on_expected_stream": USAGE in output, "other_stream_empty": not other,
                   "passed": passed}
        except (OSError, subprocess.TimeoutExpired) as exc:
            row = {"case": name, "expected_rc": expected_rc, "error": type(exc).__name__, "passed": False}
        row["elapsed_ms"] = round((clock() - started) * 1000, 3)
        rows.append(row)
    with executable.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    return {"executable_sha256": digest, "case_count": len(rows),
            "passed": sum(row["passed"] for row in rows), "cases": rows,
            "model_loaded": False, "scope": "native_loader_and_arguments_only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("runtime_bin", type=Path)
    args = parser.parse_args()
    result = probe(args.executable, args.runtime_bin)
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] == result["case_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
