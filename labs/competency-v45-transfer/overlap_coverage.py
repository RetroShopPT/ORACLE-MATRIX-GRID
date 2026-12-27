"""Experimental cross-source coverage; no clearance or corpus changes.

Inputs are final or partial tips of separately validated journals, pinned by
the caller's independently read-back receipt and immutable source manifest.
This does not revalidate the journal or re-evaluate text. The caller must
establish provenance and current source identity; missing sources are unknown.
"""
from resumable_overlap import decode, digest, encode, FIELDS, _sha
from numeric_overlap import Screen

MAX_SOURCES = 512

def coverage(candidates, engine_sha256, entries):
    """entries: (source_id, source_sha256, trusted_tip_sha256, tip_bytes).

    Reject aliases and repeated IDs rather than double-count replicas. Partial
    scans provide observed collisions but never count as completed sources.
    """
    Screen(candidates)
    ids = {c[0] for c in candidates}
    pool = digest(encode(candidates))
    if not _sha(engine_sha256) or type(entries) not in (list, tuple) or not 1 <= len(entries) <= MAX_SOURCES:
        raise ValueError("coverage scope")
    source_ids, hashes, exact, numeric = set(), set(), set(), set()
    rows = complete = next_lines = total_lines = 0
    for entry in entries:
        if type(entry) not in (list, tuple) or len(entry) != 4:
            raise ValueError("coverage entry")
        sid, source, pin, raw = entry
        if type(sid) is not int or not 0 <= sid < 512 or not _sha(source) or not _sha(pin):
            raise ValueError("coverage pin")
        if sid in source_ids or source in hashes:
            raise ValueError("duplicate source or replica")
        if type(raw) is not bytes or len(raw)>1024*1024 or digest(raw)!=pin:
            raise ValueError("coverage tip")
        p=decode(raw)
        if type(p) is not dict or set(p)!=FIELDS:
            raise ValueError("coverage schema")
        if (type(p["schema"]) is not int or p["schema"]!=1 or
            type(p["source_id"]) is not int or p["source_id"]!=sid or
            p["source_sha256"]!=source or p["candidate_sha256"]!=pool or
            p["engine_sha256"]!=engine_sha256):
            raise ValueError("coverage identity")
        n, cursor, total, size = (p[k] for k in ("rows","next_line","line_count","source_bytes"))
        if any(type(x) is not int for x in (n,cursor,total,size)) or not 0<=n<=cursor<=total<=size<=32*1024*1024:
            raise ValueError("coverage cursor")
        if type(p["complete"]) is not bool or p["complete"]!=(cursor==total) or p["clearance"] is not False:
            raise ValueError("coverage flags")
        if p["previous_sha256"] is not None and not _sha(p["previous_sha256"]):
            raise ValueError("coverage predecessor")
        for key, target in (("exact",exact),("numeric",numeric)):
            v=p[key]
            if type(v) is not list or any(type(x) is not str or x not in ids for x in v) or v!=sorted(set(v)) or (n==0 and v):
                raise ValueError("coverage sets")
            target.update(v)
        source_ids.add(sid); hashes.add(source)
        rows+=n; next_lines+=cursor; total_lines+=total; complete+=p["complete"]
    return dict(sources=len(source_ids),complete_sources=complete,partial_sources=len(source_ids)-complete,
                rows=rows,next_lines=next_lines,declared_lines=total_lines,candidates=len(ids),
                exact_rejected=len(exact),numeric_rejected=len(numeric),
                combined_rejected=len(exact|numeric),clearance=False)
