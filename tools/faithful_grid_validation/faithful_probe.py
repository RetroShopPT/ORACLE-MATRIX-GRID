"""Run a pinned Faithful BRA differential witness in isolation on Linux.

The existing GRID worker accepts only fixed probes. This is a bounded manual
validation candidate, not an instruction to dispatch arbitrary shell commands.
No model inference, training, or production mutation is performed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

BASE_COMMIT = "913d0e8a818a4aa47ec0d8f345ba5b98b17f3683"
CANDIDATE_COMMIT = "da6d138fc01af8831594bb38a7a8387579d911ed"
SOURCE_BLOBS = {
    "neo68k_exception.c": "d49b546ede2418d7f9f8f7011fadcd4255300ac2",
    "baseline_runtime.c": "f93bfad5d87d25416a2205868f27c9fd5303d08d",
    "faithful_bra_selfloop_differential.cpp": "a5a872e6dcd3ee97fbba51e353b8c2e03bd2316e",
    "neo68k_runtime.h": "df225746c4b0a25832024035875ccf26d212f7aa",
    "native68k.h": "b8445e005d1115a005897710d3d109a1d597fff0",
    "native_arm64.h": "a47c44af94836a6201ebc4f6677ea430de570e07",
    "neo68k_runtime.c": "e15d2e59cbc32225355d1563f10a79312c3c899d",
    "neo68k_exception.h": "01ea41530f9b91d67ae3674eb879b5c5d43e3c0d",
    "native_ea.h": "ec1f718159ac5cb732e08e94de23bfb374ac2e70"
}
MUSASHI_COMMIT = "313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd"
MOIRA_COMMIT = "990e3d574a12bfed5d8c8a7868ca9afb371a2824"
NEGATIVE = "FAIL kind form=0 sup=0 CCR=00 step=0 actual=00000002 expected=00000000"
POSITIVE = ("PASS BRA self-loop: 1024 bounded three-way steps; 192 stable "
            "denied-fetch guards; both forms, both modes, all initial CCR "
            "values; 10 nominal cycles per instruction")


def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def verified_sources(source_dir):
    """Read only the explicit manifest, checking each blob before execution."""
    verified = {}
    for filename, expected in SOURCE_BLOBS.items():
        path = source_dir / filename
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"missing or non-regular source: {filename}")
        data = path.read_bytes()
        if git_blob(data) != expected:
            raise ValueError(f"source hash mismatch: {filename}")
        verified[filename] = data
    return verified


def classify_pair(base_rc, base_output, candidate_rc, candidate_output):
    # Fail closed on timeouts, missing case counts, unrelated failures, or
    # a baseline that unexpectedly passes. Never report gains on string only.
    return (base_rc == 1 and base_output.strip() == NEGATIVE
            and candidate_rc == 0 and candidate_output.strip() == POSITIVE)


def run_command(argv, work, name, seconds=45):
    start = time.monotonic_ns()
    # GNU timeout bounds the process group; nice de-prioritises CPU load.
    result = subprocess.run(
        ["timeout", "--kill-after=3s", f"{seconds}s", "nice", "-n", "10",
         *map(str, argv)], cwd=work, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, timeout=seconds + 8,
        check=False, env={**os.environ, "LC_ALL": "C"})
    elapsed_ms = (time.monotonic_ns() - start) / 1e6
    (work / f"{name}.log").write_text(result.stdout, encoding="utf-8")
    return result.returncode, result.stdout, round(elapsed_ms, 3)


def checked(argv, work, name):
    rc, output, _ = run_command(argv, work, name)
    if rc:
        raise RuntimeError(f"{name} failed with code {rc}; see isolated log")
    return output.strip()


def reference_revision(root, expected, work, name):
    actual = checked(["git", "-C", root, "rev-parse", "HEAD"], work, name)
    dirty = checked(["git", "-C", root, "status", "--porcelain",
                     "--untracked-files=no"], work, name + "-status")
    if actual != expected or dirty:
        raise ValueError(f"{name} revision mismatch or tracked worktree modified")


def run(args):
    # Refuse reuse of an old destination; no production files overwritten.
    data = verified_sources(args.sources)
    work = args.output.resolve()
    work.mkdir(parents=False, exist_ok=False, mode=0o700)
    for name, blob in data.items():
        (work / name).write_bytes(blob)
    reference_revision(args.musashi_source, MUSASHI_COMMIT, work, "musashi")
    reference_revision(args.moira_source, MOIRA_COMMIT, work, "moira")
    paths = [args.musashi_build / name for name in
             ("m68kcpu.o", "m68kops.o", "softfloat/softfloat.o")]
    paths.append(args.moira_lib)
    # Prebuilt objects are explicitly caller-supplied. Record their hashes,
    # but do not claim this proves they were built from the pinned source.
    # Copy once so both variants link identical bytes.
    ref_hashes = {}
    copied = []
    for path in paths:
        if not path.is_file():
            raise ValueError("missing prebuilt reference object")
        content = path.read_bytes()
        target = work / path.name
        target.write_bytes(content)
        ref_hashes[path.name] = hashlib.sha256(content).hexdigest()
        copied.append(str(target))
    checked(["gcc", "-std=c11", "-O2", "-c", "neo68k_exception.c", "-o",
             "exception.o"], work, "compile-exception")
    checked(["g++", "-std=c++20", "-O2", "-I.", "-I" + str(args.musashi_build),
             "-I" + str(args.moira_source / "Moira"), "-c",
             "faithful_bra_selfloop_differential.cpp", "-o", "witness.o"],
            work, "compile-witness")
    results = {}
    outputs = {}
    for label, src in (("baseline", "baseline_runtime.c"),
                       ("candidate", "neo68k_runtime.c")):
        checked(["gcc", "-std=c11", "-O2", "-c", src, "-o", f"{label}.o"],
                work, f"compile-{label}")
        checked(["g++", "witness.o", "exception.o", f"{label}.o", *copied,
                 "-lm", "-o", label], work, f"link-{label}")
        rc, output, ms = run_command([str(work / label)], work, label, 20)
        results[label] = {"exit": rc, "elapsed_ms": ms}
        outputs[label] = output
    passed = classify_pair(results["baseline"]["exit"], outputs["baseline"],
                           results["candidate"]["exit"], outputs["candidate"])
    report = {"pass": passed, "base_commit": BASE_COMMIT,
              "candidate_commit": CANDIDATE_COMMIT,
              "source_blobs_verified": len(data),
              "reference_sources": {"musashi": MUSASHI_COMMIT, "moira": MOIRA_COMMIT},
              "reference_object_sha256": ref_hashes,
              "prebuilt_reference_provenance_verified": False,
              "results": results,
              "candidate_three_way_steps": 1024 if passed else None,
              "candidate_denied_fetch_guards": 192 if passed else None,
              "nominal_clocks": 10 if passed else None,
              "latency_comparable": False, "training": False,
              "promoted": False, "scheduler_dispatch": False}
    (work / "report.json").write_text(json.dumps(report, indent=2) + "\n",
                                      encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sources", "musashi-source", "moira-source",
                 "musashi-build", "moira-lib", "output"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(),
                            required=True)
    args = parser.parse_args()
    return run(args)


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main())
