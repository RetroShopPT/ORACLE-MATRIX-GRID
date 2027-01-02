"""Single synthetic comparison with repeated, partial and upper-word aliases."""
from lsr_exclusions import audit, digest
from lsr_pairs import controls


def run():
    old = controls(range(6000), 300, 410)
    # First 30 distinct pairs. Both halves exposed in ten, one in twenty.
    bases = sorted({x & 65534 for x in old})[:30]
    history = [x + 65536 for x in bases] + [x + 1 for x in bases[:10]]
    new, result = audit(old, {"history":history}, expected=digest(old), seed=301)
    def score(data):
        return len(set(x % 65536 for x in data) & set(x % 65536 for x in history))
    assert score(old) == 40 and score(new) == 0
    assert sum(a == b for a,b in zip(old,new)) == 540
    assert result["replaced_pairs"] == 30
    return score(old), score(new), result["retained"]


if __name__ == "__main__":
    print(run())
