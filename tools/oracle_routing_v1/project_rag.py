"""Join reviewed and indexed evidence for an explicitly pinned project."""
from contextlib import closing
from pathlib import Path
import sqlite3

from tools.olie_project_teacher.knowledge import retrieve as reviewed


def retrieve_snapshot(ledger, project, commit, query, *, scopes, search=None):
    """scopes is an operator-supplied mapping of local index IDs to GitHub repos."""
    if project not in scopes:
        raise ValueError("Unknown project")
    repo = scopes[project]
    path = Path(ledger)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe ledger")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        facts = reviewed(db, repo, commit, query)["evidence"]
    if search is None:
        from olie_intelligence import retrieve as search
    result = search(project, query, "pt", False, 5)
    if result["project"] != project:
        raise ValueError("Incorrect index scope")
    chunks = [c for c in result["evidence"] if c["commit"] == commit]
    return {"repo": repo, "commit": commit, "reviewed": facts[:3],
            "indexed": chunks[:5 - min(3, len(facts))], "training": False}
