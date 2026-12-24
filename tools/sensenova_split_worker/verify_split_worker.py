"""Offline qualification of the pinned upstream main() CLI dispatch.

No model, runtime library, GPU, network, server or worker is actually started.
The real upstream function is compiled with instrumented stubs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import tempfile
import time

PIN = "757d60d89cd1759679ca64eee1ab281520644e58"
SOURCE_SHA256 = "03484d86909c33c2e8c177acf3ead14833a65a0538f9b81163fd6d60321e27e2"
REL = Path("src/llama.cpp/tools/server/sensenova-decision-infer.cpp")
STUBS = r'''
#include <iostream>
#include <string>
#include <iterator>
#include <stdexcept>
#include <initializer_list>
enum {LOG_LEVEL_ERROR};
int common_log_default_callback;
void common_log_set_verbosity_thold(int) {}
void llama_log_set(int, void*) {}
void mtmd_helper_log_set(int, void*) {}
void llama_backend_init() {}
void llama_backend_free() {}
int read_local_video_file, cached_video_origin;
struct json {
    static json parse(const std::string&) { return {}; }
    std::string dump() const { return "single"; }
};
struct decision_model {
    decision_model(const char* m, const char* p) {
        std::cout << m << "\n" << p << "\n";
    }
    json infer(json, std::initializer_list<int>) { return {}; }
};
void serve_worker(decision_model&) { std::cout << "worker\n"; }
'''
# name, argv, exit status, constructor/dispatch output (None = usage only)
CASES = [
    ("legacy_single", ["model.gguf"], 0, "model.gguf\nmodel.gguf\nsingle\n"),
    ("legacy_split_single", ["model.gguf", "projection.gguf"], 0,
     "model.gguf\nprojection.gguf\nsingle\n"),
    ("legacy_worker", ["model.gguf", "--worker"], 0, "model.gguf\nmodel.gguf\nworker\n"),
    ("split_worker", ["model.gguf", "projection.gguf", "--worker"], 0,
     "model.gguf\nprojection.gguf\nworker\n"),
    ("split_worker_spaces", ["a b.gguf", "c d.gguf", "--worker"], 0,
     "a b.gguf\nc d.gguf\nworker\n"),
    ("no_model", [], 2, None),
    ("unexpected_4th", ["model.gguf", "projection.gguf", "unexpected"], 2, None),
    ("repeated_worker", ["model.gguf", "--worker", "--worker"], 2, None),
    ("worker_as_model", ["--worker"], 2, None),
    ("empty_model", [""], 2, None),
    ("empty_projector", ["model.gguf", ""], 2, None),
    ("empty_split_projector", ["model.gguf", "", "--worker"], 2, None),
    ("extra_arg", ["a", "b", "c", "--worker"], 2, None),
    ("help", ["--help"], 0, None),
    ("help_legacy_location", ["a", "--help"], 0, None),
]
def qualify(source, out, compiler):
    # Compile EXACT main() and usage from the source with backend stubs only.
    entry = source[source.index("static void print_usage(std::ostream & os) {"):]
    cpp = out.with_suffix(".cpp")
    cpp.write_text(STUBS + entry, encoding="utf-8")
    subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    str(cpp), "-o", str(out)], check=True)
    results = {}
    for name, args, expected_rc, expected_output in CASES:
        start = time.perf_counter_ns()
        run = subprocess.run([str(out), *args], input="{}", encoding="utf-8",
                             capture_output=True, timeout=5)
        elapsed = time.perf_counter_ns() - start
        ok = run.returncode == expected_rc
        if expected_output is not None:
            ok &= run.stdout == expected_output and run.stderr == ""
        else:
            stream = run.stdout if expected_rc == 0 else run.stderr
            quiet = run.stderr if expected_rc == 0 else run.stdout
            ok &= stream.startswith("Usage:") and quiet == ""
        results[name] = {"passed": bool(ok), "exit": run.returncode, "elapsed_ns": elapsed}
    return results

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream_source", type=Path, help="Pinned C++ source file")
    parser.add_argument("--compiler", default="c++")
    args = parser.parse_args()
    raw = args.upstream_source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise SystemExit("Source SHA-256 mismatch; do not apply patch")
    with tempfile.TemporaryDirectory(prefix="sense-cli-") as work:
        root = Path(work)
        path = root / REL
        path.parent.mkdir(parents=True)
        path.write_bytes(raw)
        baseline = qualify(raw.decode(), root / "baseline", args.compiler)
        patch = Path(__file__).with_name("split-projector-worker.patch").resolve()
        subprocess.run(["git", "apply", "--check", str(patch)], cwd=root, check=True)
        subprocess.run(["git", "apply", str(patch)], cwd=root, check=True)
        candidate = qualify(path.read_text(encoding="utf-8"), root / "candidate", args.compiler)
        expected_failures = {
            "split_worker", "split_worker_spaces", "worker_as_model",
            "empty_model", "empty_projector",
        }
        baseline_failures = {name for name, result in baseline.items() if not result["passed"]}
        candidate_failures = {name for name, result in candidate.items() if not result["passed"]}
        print(json.dumps({"scope": "stubbed_native_cli_not_inference", "source_commit": PIN,
                          "baseline": baseline, "candidate": candidate,
                          "baseline_failures": sorted(baseline_failures),
                          "candidate_failures": sorted(candidate_failures)}, indent=2))
        if baseline_failures != expected_failures or candidate_failures:
            raise SystemExit(1)

if __name__ == "__main__":
    main()
