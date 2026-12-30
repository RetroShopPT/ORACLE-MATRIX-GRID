"""Read-only reconciliation of projected metadata from independent sources.

Timestamps are integer Unix seconds at observation, not job start. A count
of zero means no matching evidence supplied. Never infer absence of work,
a lease, causality, or a successful job from these observations.
"""
from lease_health import INTERVAL_SECONDS, MAX_SLOTS, summarize


def _rows(rows, limit):
    if type(rows) is not list or len(rows) > limit:
        raise ValueError("invalid collection")
    for row in rows:
        if type(row) is not dict:
            raise ValueError("invalid row")
        yield row


def _integer(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("invalid integer")
    return value


def reconcile(start, end, records, *, nats, reports, deferrals):
    """Use one normalized snapshot per source. Only summary counts leave here.

    Normalize report_id to a stable integer within the entire snapshot.
    Reject competing versions rather than selecting one by input order.
    Deferrals count once per occupied slot even across overlapping samples.
    """
    base = summarize(start, end, records)
    cycles = {r["slot"] for r in records}

    def checked(slot):
        if not start <= slot < end:
            raise ValueError("observation outside window")
        return slot

    def bucket(row):
        return checked(_integer(row.get("observed_at")) // INTERVAL_SECONDS)

    outcomes = {}
    for row in _rows(nats, MAX_SLOTS):
        slot = checked(_integer(row.get("slot")))
        if slot in outcomes:
            raise ValueError("duplicate lab result")
        if row.get("status") == "pass" and row.keys() == {"slot", "status"}:
            outcomes[slot] = "pass"
        elif (row.get("status") == "failed" and row.keys() == {"slot", "status", "error"}
              and row["error"] in ("TimeoutError", "other")):
            outcomes[slot] = row["error"]
        else:
            raise ValueError("invalid lab projection")

    deferred = set()
    for row in _rows(deferrals, MAX_SLOTS * 64):
        if row.keys() != {"status", "observed_at"} or row["status"] != "resource_deferred":
            raise ValueError("invalid deferral")
        deferred.add(bucket(row))

    seen, occupied = {}, set()
    updates = during = timeout_updates = missing_cycle = 0
    timeouts = {i for i, status in outcomes.items() if status == "TimeoutError"}
    for row in _rows(reports, MAX_SLOTS * 64):
        if row.keys() != {"report_id", "observed_at", "optimizer_updates"}:
            raise ValueError("invalid report projection")
        slot = bucket(row)
        key = _integer(row["report_id"])
        count = _integer(row["optimizer_updates"])
        if not key or not count:
            raise ValueError("positive report id and updates required")
        if key in seen:
            if row != seen[key]:
                raise ValueError("conflicting report")
            continue
        seen[key] = row
        occupied.add(slot)
        updates += count
        missing_cycle += slot not in cycles
        if slot in timeouts:
            during += 1
            timeout_updates += count

    passed = sum(status == "pass" for status in outcomes.values())
    counts = dict(pass_slots=passed, failed_slots=len(outcomes)-passed,
                  missing_slots=end-start-len(outcomes), timeout_slots=len(timeouts),
                  report_slots=len(occupied), reports=len(seen), updates=updates,
                  deferred_slots=len(deferred), timeout_with_reports=len(timeouts & occupied),
                  reports_in_timeouts=during, updates_in_timeouts=timeout_updates,
                  deferred_with_reports=len(deferred & occupied),
                  reports_without_cycle=missing_cycle)
    return dict(coordinator=base, observations=counts)
