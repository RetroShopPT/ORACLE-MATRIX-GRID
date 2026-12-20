"""Per-call adapter for the existing authenticated Oracle bridge."""
import platform
import re
import sqlite3
from pathlib import Path
from contextlib import closing
from .c_limits import explain_limit
from .core import ModelPair
from .routing import OracleRouter
from .teacher import ask_local
from .knowledge import retrieve


def project_evidence(repo, commit, query, path=None):
    db_path = Path(path) if path else Path(__file__).with_name("reviewed-v1.sqlite3")
    if db_path.is_symlink() or not db_path.is_file():
        return []
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        return retrieve(db, repo, commit, query)["evidence"]


def ask(http, endpoint, question):
    node = platform.node()
    exercise = re.fullmatch(
        r"(?:procura|pesquisa|encontra|mostra(?:-me)?|find|search for)\s+"
        r"(?:(?:um|uns|an|some)\s+)?(?:exercícios?|exercicios?|exercises?)\s+"
        r"(?:(?:de|em|in)\s+)?c\+\+\s+(?:(?:sobre|para|on|about)\s+)?(.{2,300})",
        question.strip(), re.I)
    if exercise and (Path(__file__).parent/'local-state-v4'/'cpp-v4.json').is_file():
        question='/cpp '+exercise[1]
    if question.startswith(('/cpp ', '/semantic ')):
        from .semantic_v4 import search
        return dict(node=node, model="multilingual-e5-small", route="semantic-local",
                    answer=search(question), complete=True, status="retrieved_candidates",
                    generation_performed=False)
    # Explicit snapshot lookup never forwards private facts to a model.
    if question.startswith("/project "):
        match = re.fullmatch(r"/project ([\w.-]+/[\w.-]+)@([a-f0-9]{40}) (.{1,350})", question)
        if not match:
            raise ValueError("Use /project owner/repo@full_commit question")
        rows = project_evidence(*match.groups())
        answer = "\n".join(f"{r['fact']} [{r['path']} @ {r['commit']}]" for r in rows)
        return dict(node=node, model="OLIE", route="reviewed-snapshot",
                    status="retrieved" if rows else "insufficient_evidence",
                    answer=answer or "Sem evidência revista para esta versão e pergunta.")
    reference = explain_limit(question)
    if reference:
        return dict(node=node, model="OLIE", route="c-reference", answer=reference,
                    complete=True, status="reviewed_reference", generation_performed=False)
    route = OracleRouter().route(question, 0.65, ModelPair("teacher", "quick"))
    budget = 512 if route == "teacher" else 256
    # Keep the original question first for the existing gateway classifier.
    if (route == "teacher" and re.search(r"\bC(?:\d{2})?\b(?![+#])", question)
            and re.search(r"\b(overflow|INT_MAX|INT_MIN|signed|unsigned|inteiros?)\b", question, re.I)):
        hint = ("\n\nTechnical context (ISO C, ordinary non-atomic integers): signed "
                "addition, subtraction or multiplication outside the result type range "
                "has undefined behavior. Unsigned arithmetic is modular. Apply only "
                "when relevant, use the precise term in the requested language and "
                "respect the requested output format. Do not assume a bit width. "
                "For conceptual questions, answer briefly without unsolicited "
                "examples or links. Never evaluate signed overflow to detect it.")
        if len(question) + len(hint) <= 7000:
            question += hint
    result = ask_local(http, endpoint, question, budget)
    return dict(result, node=node, model="ORACLE FUSION AUTO", route=route)
