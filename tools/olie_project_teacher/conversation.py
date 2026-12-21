"""Private, bounded conversation review queue for OLIE Project Teacher.

No crawling, model calls, raw chats, networking, or training. A candidate is
never an approved project fact. Only a separate, exact reviewed fact can
qualify a candidate; the operator remains responsible for source verification.
"""
import argparse
import hashlib
import json
import re
from contextlib import closing
from datetime import date
from pathlib import Path
if __package__:
    from .knowledge import connect, load, REPO, SECRET, SHA
else:
    from knowledge import connect, load, REPO, SECRET, SHA

MAX_BATCH = 100
MAX_NOTES = 2000
MAX_SOURCES = 6000
KINDS = {"decision", "reported", "question", "exercise"}
CONTACT = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|https?://|\b(?:\d[ -]?){9,}\b", re.I)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def normalize(value, limit):
    if not isinstance(value, str) or not 1 <= len(value) <= limit:
        raise ValueError("Invalid text size")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Control characters")
    value = " ".join(value.split())
    if not value or SECRET.search(value) or CONTACT.search(value):
        raise ValueError("Unsafe or empty text")
    return value


def queue(db):
    db.executescript("""
      CREATE TABLE IF NOT EXISTS conversation_candidates(
        id TEXT PRIMARY KEY, repo TEXT NOT NULL, topic TEXT NOT NULL,
        summary TEXT NOT NULL, kind TEXT NOT NULL,
        fact_id TEXT REFERENCES facts(id));
      CREATE TABLE IF NOT EXISTS conversation_sources(
        id TEXT NOT NULL REFERENCES conversation_candidates(id),
        source_ref TEXT NOT NULL, observed_date TEXT NOT NULL,
        PRIMARY KEY(id,source_ref,observed_date));
    """)


def stage(db, rows, *, approved=False):
    if approved is not True:
        raise PermissionError("Explicit sanitization and local review required")
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_BATCH:
        raise ValueError("Invalid batch")
    parsed = []
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
            "repo", "topic", "summary", "kind", "source_ref", "observed_date"
        }:
            raise ValueError("Fields must be exact; never submit raw chats")
        repo, kind, ref, observed = (row[k] for k in
            ("repo", "kind", "source_ref", "observed_date"))
        if not isinstance(repo, str) or not REPO.fullmatch(repo):
            raise ValueError("Invalid repository")
        if not isinstance(kind, str) or kind not in KINDS:
            raise ValueError("Invalid kind")
        if not isinstance(ref, str) or not re.fullmatch(r"chat:[a-zA-Z0-9_-]{1,100}", ref):
            raise ValueError("Use an opaque conversation reference")
        if not isinstance(observed, str) or date.fromisoformat(observed).isoformat() != observed:
            raise ValueError("Use ISO date")
        topic = normalize(row["topic"], 80)
        summary = normalize(row["summary"], 600)
        key = fingerprint([repo, topic.casefold(), summary.casefold(), kind])
        parsed.append((key, repo, topic, summary, kind, ref, observed))
    before = db.total_changes
    with db:
        for key, repo, topic, summary, kind, ref, observed in parsed:
            if not db.execute("SELECT 1 FROM projects WHERE repo=?", (repo,)).fetchone():
                raise ValueError("Unknown project")
            db.execute("INSERT OR IGNORE INTO conversation_candidates VALUES(?,?,?,?,?,NULL)",
                       (key, repo, topic, summary, kind))
            db.execute("INSERT OR IGNORE INTO conversation_sources VALUES(?,?,?)",
                       (key, ref, observed))
        counts = status(db)
        if counts["candidates"] > MAX_NOTES or counts["sources"] > MAX_SOURCES:
            raise ValueError("Queue budget exceeded")
    return {**counts, "new_rows": db.total_changes-before, "training": False}


def qualify(db, candidate_id, fact_id, *, approved=False):
    """Match existing reviewed evidence, not an LLM response or chat claim."""
    if approved is not True:
        raise PermissionError("Independent source review required")
    if not all(isinstance(x, str) and re.fullmatch(r"[a-f0-9]{64}", x)
               for x in (candidate_id, fact_id)):
        raise ValueError("Invalid identifiers")
    with db:
        cand = db.execute("SELECT repo,topic,summary,fact_id FROM conversation_candidates WHERE id=?",
                          (candidate_id,)).fetchone()
        fact = db.execute("SELECT repo,topic,fact FROM facts WHERE id=? AND reviewed=1",
                          (fact_id,)).fetchone()
        if not cand or not fact or cand[:3] != fact or cand[3] not in (None, fact_id):
            raise ValueError("Reviewed exact matching repository, topic and summary required")
        db.execute("UPDATE conversation_candidates SET fact_id=? WHERE id=?",
                   (fact_id, candidate_id))
    return {"status": "linked_to_reviewed_evidence", "training": False}


def status(db):
    c = db.execute("SELECT COUNT(*),COUNT(fact_id) FROM conversation_candidates").fetchone()
    return {"candidates": c[0], "linked": c[1], "review_required": c[0]-c[1],
            "sources": db.execute("SELECT COUNT(*) FROM conversation_sources").fetchone()[0],
            "model_training_verified": False}


def review_queue(db):
    return [{"id": a, "repo": b, "topic": c, "summary": d, "kind": e,
             "sources": f, "conflicting_claims": g > 1}
            for a,b,c,d,e,f,g in db.execute("""
              SELECT c.id,c.repo,c.topic,c.summary,c.kind,
                (SELECT COUNT(*) FROM conversation_sources s WHERE s.id=c.id),
                (SELECT COUNT(DISTINCT lower(x.summary)) FROM conversation_candidates x
                 WHERE x.repo=c.repo AND lower(x.topic)=lower(c.topic))
              FROM conversation_candidates c WHERE c.fact_id IS NULL ORDER BY c.id LIMIT 100
            """)]


def inventory(db):
    """Compare local evidence IDs only; not authentication or content transfer."""
    ids = sorted({row[0] for row in db.execute(
        "SELECT fact_id FROM conversation_candidates WHERE fact_id IS NOT NULL")})
    return {"schema": 1, "reviewed_evidence_ids": ids,
            "digest": fingerprint(ids), "content_transferred": False, "training": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser("stage")
    s.add_argument("input", type=Path)
    s.add_argument("--approve-local", required=True, action="store_true")
    q = sub.add_parser("qualify")
    q.add_argument("candidate")
    q.add_argument("fact")
    q.add_argument("--approve-local", required=True, action="store_true")
    for action in ("status", "review", "inventory"):
        sub.add_parser(action)
    a = parser.parse_args()
    with closing(connect(a.db)) as db:
        queue(db)
        if a.action == "stage":
            result = stage(db, load(a.input), approved=a.approve_local)
        elif a.action == "qualify":
            result = qualify(db, a.candidate, a.fact, approved=a.approve_local)
        else:
            result = {"status":status,"review":review_queue,"inventory":inventory}[a.action](db)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
