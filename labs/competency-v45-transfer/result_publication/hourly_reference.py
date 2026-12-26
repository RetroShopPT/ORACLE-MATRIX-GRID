"""Experimental reference: existing hourly report selection/aggregation, parameterized."""
import collections
import datetime as dt
import hashlib
import json


def reference(runs, start, end):
    def load(p):
        return json.loads(p.read_bytes())

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def stamp(x):
        return (dt.datetime.fromtimestamp(x, dt.timezone.utc)
                if isinstance(x, (int, float))
                else dt.datetime.fromisoformat(x.replace("Z", "+00:00")))

    reports = []
    errors = 0
    scores = collections.Counter()
    domains = collections.Counter()
    for p in runs.iterdir():
        if not p.is_dir():
            continue
        f = p / "report.json"
        try:
            if not f.is_file() or not start.timestamp()-300 <= f.stat().st_mtime < end.timestamp()+300:
                continue
            j = load(f)
            if not start <= stamp(j["observed_at"]) < end:
                continue
            row = {k: j.get(k) for k in (
                "observed_at", "domain", "evaluation_scope", "train_presentations",
                "optimizer_updates", "accepted_experimental", "adapter_saved", "promoted",
                "batch_split_sha256")}
            row.update(run=p.name, report_sha256=sha(f))
            reports.append(row)
            domains[j["domain"]] += 1
            for split in ("validation", "test"):
                z = j.get("scores", {}).get(split, {})
                for k in ("total", "baseline", "candidate", "regressions"):
                    if type(z.get(k)) is int:
                        scores[f"{split}_{k}"] += z[k]
        except (OSError, ValueError, TypeError, KeyError):
            errors += 1
    reports.sort(key=lambda r: r["observed_at"])
    windows = {
        "reports": len(reports),
        "presentations": sum(x["train_presentations"] or 0 for x in reports),
        "optimizer_updates": sum(x["optimizer_updates"] or 0 for x in reports),
        "accepted": sum(x["accepted_experimental"] is True for x in reports),
        "saved": sum(x["adapter_saved"] is True for x in reports),
        "promoted": sum(x["promoted"] is True for x in reports),
    }
    return {"reports": reports, "windows": windows, "domains": dict(domains),
            "scores": dict(scores), "errors": errors}
