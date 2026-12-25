"""One-shot offline runtime integrity and device enumeration contract.

No model, server, download or deployment. Caller owns the experimental profile
and must acquire the existing cooperative resource lease for CLI execution.
"""
from contextlib import ExitStack
from pathlib import Path
import os
import re
import subprocess
import time
import zipfile

from checkpoint_stage import plain, read_payload
from local_stage import GuardedReader
from resumable_runtime import must_allow
from stage_runtime import PINS, plan, verify


def inventory(profile, allowed, pins=PINS):
    """Match every staged byte to the reverified immutable source ZIPs."""
    root = Path(profile) / "runtime-b13368"
    plain(root, directory=True)
    total = 0
    with ExitStack() as stack:
        archives = []
        for pin in pins:
            path = Path(profile)/pin.name
            plain(path)
            stream = stack.enter_context(path.open("rb"))
            verify(GuardedReader(stream, allowed), pin)
            archives.append(stack.enter_context(zipfile.ZipFile(stream)))
        files = plan(archives)
        expected = {parts for _, _, parts in files}
        dirs = {parts[:i] for parts in expected for i in range(1, len(parts))}
        actual = set()
        def visit(directory, prefix=()):
            for path in directory.iterdir():
                must_allow(allowed)
                parts = prefix+(path.name,)
                if parts in dirs:
                    plain(path, directory=True)
                    visit(path, parts)
                elif parts in expected:
                    plain(path)
                    actual.add(parts)
                else:
                    raise ValueError("unexpected runtime object")
        visit(root)
        if actual != expected:
            raise ValueError("missing runtime entry")
        for archive, info, parts in files:
            with archive.open(info) as source, root.joinpath(*parts).open("rb") as staged:
                reference = read_payload(source, info.file_size, allowed)
                candidate = read_payload(staged, info.file_size, allowed)
            if reference != candidate or reference[1] != info.CRC:
                raise ValueError("runtime content mismatch")
            total += info.file_size
    return {"verified_files": len(files), "verified_bytes": total,
            "archive_bytes": sum(pin.size for pin in pins)}


# Immutable release tag b13368 resolves to this upstream commit.
# The pinned Windows CLI reports the nine-character lowercase abbreviation.
PINNED_BUILD = 13368
PINNED_VERSION = "1.2.0-dev"
PINNED_COMMIT = "7b923e60af99239b876f33c192b736623ab573cf"


def version_ok(output, revision=PINNED_BUILD):
    """Fail closed on any version/commit other than the pinned runtime."""
    if revision != PINNED_BUILD or not isinstance(output, str) or len(output) > 32768:
        return False
    rows = [line.strip(" \t") for line in output.splitlines()
            if line.lstrip(" \t").casefold().startswith("version:")]
    expected = f"version: {PINNED_VERSION} (build {PINNED_BUILD}, commit {PINNED_COMMIT[:9]})"
    return rows == [expected]


_DEVICE = re.compile(r"\s*CUDA0: (?:NVIDIA )?Quadro RTX 4000 \((\d+) MiB, (\d+) MiB free\)\s*")


def device_result(output, minimum_free=6000):
    """Only accept the documented b13368 enumeration block, not init chatter."""
    lines = output.splitlines()
    markers = [i for i, line in enumerate(lines) if line.strip() == "Available devices:"]
    if len(markers) != 1:
        raise ValueError("missing or ambiguous device listing")
    rows = [line for line in lines[markers[0]+1:] if line.strip()]
    if len(rows) != 1:
        raise ValueError("unexpected device count")
    match = _DEVICE.fullmatch(rows[0])
    if not match:
        raise ValueError("unexpected CUDA device")
    total, free = map(int, match.groups())
    if not (7900 <= total <= 8192 and minimum_free <= free <= total):
        raise ValueError("unexpected device memory or insufficient reserve")
    return {"device": "CUDA0", "gpu": "Quadro RTX 4000",
            "total_mib": total, "free_mib": free}


def probe(runtime, allowed, lease, runner=subprocess.run):
    """Fixed two commands, bounded, in the verified runtime. No fallback launch."""
    runtime = Path(runtime).resolve(strict=True)
    executable = runtime/"llama-cli.exe"
    plain(executable)
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "COMSPEC"}}
    system_root = env.get("SystemRoot", env.get("SYSTEMROOT", r"C:\Windows"))
    env["PATH"] = os.pathsep.join([str(runtime), str(Path(system_root)/"System32"), system_root])
    results = {}
    must_allow(allowed)
    with lease():
        for flag in ("--version", "--list-devices"):
            must_allow(allowed)
            start = time.monotonic()
            result = runner([str(executable), flag], cwd=runtime, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, errors="replace",
                            timeout=5, check=False)
            elapsed = time.monotonic()-start
            if result.returncode or len(result.stdout) > 32768:
                raise ValueError("runtime command failed or output exceeded limit")
            if flag == "--version":
                if not version_ok(result.stdout):
                    raise ValueError("unexpected runtime revision")
                results["version"] = 13368
                results["version_seconds"] = elapsed
            else:
                results.update(device_result(result.stdout))
                results["devices_seconds"] = elapsed
            must_allow(allowed)
    return results
