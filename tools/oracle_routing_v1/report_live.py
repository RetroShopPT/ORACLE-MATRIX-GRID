"""Print per-case evaluation timing without printing prompts, outputs or hostnames."""
import json
from pathlib import Path
import sys


def report(results):
    for case in results:
        name = case["vars"]["name"]
        if name not in ("reference", "overflow", "boundary"):
            raise ValueError("Unexpected evaluation case")
        elapsed = case.get("latencyMs")
        seconds = round(elapsed / 1000, 2) if isinstance(elapsed, (int,float)) else None
        yield {"case": name, "pass": case.get("success") is True, "seconds": seconds}


if __name__ == "__main__":
    data = json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(list(report(data["results"]["results"]))))
