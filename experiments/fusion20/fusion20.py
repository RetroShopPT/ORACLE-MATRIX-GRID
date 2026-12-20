"""ORACLE FUSION 2.0 candidate. Opt-in, local, read-only batch lookups."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy


def windows_lookup(question):
    from oracle_routing_v1 import fusion13, olie_div
    return olie_div.lookup_div(question) or fusion13.exact(question)


def batch(questions, *, allowed, lookup=windows_lookup, workers=1):
    """One trusted context per call. No history, remote operations or model calls."""
    if type(workers) is not int or workers not in (1, 2):
        raise ValueError("one or two workers required")
    if not isinstance(questions, (list, tuple)) or not 1 <= len(questions) <= 32:
        raise ValueError("expected 1..32 standalone questions")
    keys = tuple(questions)
    if any(type(q) is not str or not q.strip() or len(q) > 200 for q in keys):
        raise ValueError("invalid question")

    def resolve(q):
        try:
            if allowed() is not True:
                return {"status": "deferred"}
            row = lookup(q)
            if (isinstance(row, dict) and row.get("complete") is True
                    and row.get("generation_performed") is False
                    and isinstance(row.get("answer"), str) and row["answer"].strip()):
                return {"status": "answered", "answer": row["answer"]}
            return {"status": "unresolved"}
        except Exception:
            return {"status": "error"}

    unique = tuple(dict.fromkeys(keys))
    if workers == 1:
        results = dict(zip(unique, map(resolve, unique)))
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            results = dict(zip(unique, pool.map(resolve, unique)))
    return [deepcopy(results[q]) for q in keys]
