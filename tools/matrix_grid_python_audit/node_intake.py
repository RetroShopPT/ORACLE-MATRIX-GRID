#!/usr/bin/env python3
"""Offline MATRIX GRID capability intake. Reports are untrusted; no enrollment,
network access, command execution, or workload scheduling takes place."""
import argparse
import hashlib
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from validate_report import validate

MAX_BYTES = 1024 * 1024
GIB = 1024**3
PLANNED = {"windows-01": "Windows", "windows-02": "Windows", "linux-01": "Linux"}

def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result

def intake(paths, now=None):
    if len(paths) > len(PLANNED):
        raise ValueError("Too many reports")
    now = now or datetime.now(timezone.utc)
    result = {}
    for path in paths:
        with path.open("rb") as f:
            data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Oversized report")
        d = validate(json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique))
        node = d["node"].lower()
        if node not in PLANNED or d["os"]["family"] != PLANNED[node]:
            raise ValueError("Unexpected node label or operating system")
        if node in result:
            raise ValueError("Duplicate node label; select one report per machine")
        date = datetime.fromisoformat(d["observed_at"].replace("Z", "+00:00"))
        if date > now + timedelta(minutes=5) or date < now - timedelta(hours=48):
            raise ValueError("Report outside freshness window; recollect")
        memory = d["memory"]
        if memory["available_bytes"] is not None and memory["total_bytes"] is not None and memory["available_bytes"] > memory["total_bytes"]:
            raise ValueError("Invalid memory capacity")
        for disk in d["storage"]:
            if disk["free_bytes"] is not None and disk["total_bytes"] is not None and disk["free_bytes"] > disk["total_bytes"]:
                raise ValueError("Invalid disk capacity")
        cpu = d["cpu"]
        if cpu["logical_cores"] is not None and cpu["physical_cores"] is not None and cpu["physical_cores"] > cpu["logical_cores"]:
            raise ValueError("Invalid CPU count")
        max_disk = max((x["free_bytes"] for x in d["storage"] if x["free_bytes"] is not None), default=None)
        vram = max((x["vram_bytes"] for x in d["gpu"]["nvidia"] if x["vram_bytes"] is not None), default=None)
        candidates = []
        if cpu["logical_cores"] and any(d["tools_on_path"].get(k) for k in ("clang", "gcc", "cl")):
            candidates.append("native_build_probe")
        if any(d["tools_on_path"].get(k) for k in ("verilator", "iverilog", "ghdl", "quartus_sh")):
            candidates.append("hdl_tool_probe")
        if vram and d["tools_on_path"].get("nvcc"):
            candidates.append("cuda_runtime_probe")
        if d["tools_on_path"].get("python"):
            candidates.append("python_runtime_probe")
        result[node] = {"node": node, "observed_at": date.isoformat(),
            "report_sha256": hashlib.sha256(data).hexdigest(),
            "source": "untrusted_local_inventory", "os_family": PLANNED[node],
            "logical_cores_reported": cpu["logical_cores"],
            "memory_bytes_reported": memory["total_bytes"],
            "largest_volume_free_bytes_reported": max_disk,
            "nvidia_max_vram_bytes_reported": vram,
            "storage_25gib_headroom_reported": None if max_disk is None else max_disk > 25 * GIB,
            "candidate_validation_probes": candidates,
            "enrollment": "not_authorized", "reachable": None, "execution_enabled": False}
    return {"schema": "matrix-grid.intake.v1", "status": "inventory_only", "nodes": [result[n] for n in sorted(result)],
            "awaiting_reports": [n for n in PLANNED if n not in result], "network_enabled": False,
            "scheduler_enabled": False, "authorized_nodes": []}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", nargs="*", type=Path)
    parser.add_argument("--out", type=Path, help="New JSON file; never overwrites")
    args = parser.parse_args()
    try:
        combined = intake(args.reports)
        payload = json.dumps(combined, indent=2, allow_nan=False)
        if args.out:
            with args.out.open("x", encoding="utf-8") as f:
                f.write(payload + "\n")
        else:
            print(payload)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"Intake rejected: {exc}\n")

if __name__ == "__main__":
    main()
