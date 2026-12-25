"""Reproducible five-case synthetic comparison; no executables are launched."""
import json
from test_runtime_probe import RuntimeProbeTest


def compare():
    rows = []
    for case, expected in (("exact", True), ("same_size_corrupt", False),
                           ("extra_dll", False), ("missing_dll", False),
                           ("archive_corrupt", False)):
        fixture = RuntimeProbeTest()
        fixture.setUp()
        try:
            if case == "same_size_corrupt":
                path = fixture.runtime/"ggml.dll"
                path.write_bytes(b"x"*path.stat().st_size)
            if case == "extra_dll":
                (fixture.runtime/"extra.dll").write_bytes(b"x")
            if case == "missing_dll":
                (fixture.runtime/"ggml.dll").unlink()
            if case == "archive_corrupt":
                path = fixture.root/"test.zip"
                path.write_bytes(b"x"*path.stat().st_size)
            baseline = all((fixture.runtime/name).is_file()
                           and (fixture.runtime/name).stat().st_size == len(data)
                           for name, data in (("llama-cli.exe", b"synthetic executable"),
                                              ("ggml.dll", b"synthetic library")))
            try:
                fixture.verify()
                candidate = True
            except ValueError:
                candidate = False
            rows.append(dict(case=case, expected=expected, baseline=baseline,
                             candidate=candidate))
        finally:
            fixture.doCleanups()
    return {"cases": rows,
            "baseline_correct": sum(row["baseline"] == row["expected"] for row in rows),
            "candidate_correct": sum(row["candidate"] == row["expected"] for row in rows)}


if __name__ == "__main__":
    result = compare()
    print(json.dumps(result))
    if result["candidate_correct"] != len(result["cases"]):
        raise SystemExit(1)
