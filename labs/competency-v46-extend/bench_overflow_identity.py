"""One experimental V-flag identity: preserve the pinned PR78 route contract.

The prior signed-interval implementation remains the baseline. This benchmark
does not contact inference or production, nor admit its synthetic evaluation
cases to training.
"""
import argparse
import json
from pathlib import Path
from bench_extended_latency import evaluate, load

BASELINE_COMMIT = "d3944ccffff63042a400fefc298b710507f0a553"
BASELINE_SHA256 = "5aeaa4b94314779bb5b2179ccff5591815599332beb3bdbdc3722b5d22ab2715"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, choices=(15, 31, 51), default=51)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    baseline = load(here / "extended_ccr.py", "overflow_baseline", BASELINE_SHA256)
    candidate = load(here / "experimental_overflow_identity.py", "overflow_candidate")
    result = evaluate(baseline, candidate, args.rounds)
    result["baseline_commit"] = BASELINE_COMMIT
    result["baseline_sha256"] = BASELINE_SHA256
    result["hypothesis"] = "replace signed interval conversion with sign-bit relation, preserving X-inclusive result"
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
