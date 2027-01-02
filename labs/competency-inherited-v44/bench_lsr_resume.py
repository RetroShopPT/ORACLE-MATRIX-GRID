"""Synthetic interruption after 149 cases. No timing or inference claim."""
from lsr_pairs import carry, controls, digest
from lsr_resume import advance, inspect, plan


def run(xs, reference):
    spec = plan(xs, ordered=digest(xs), report="a"*64, weights="b"*64,
                config="c"*64, revision="d"*40, method="e"*64)

    def simulate(resume, interrupt):
        calls = 0
        records = []

        def evaluate(part):
            nonlocal calls
            hits = 0
            for x in part:
                calls += 1
                assert reference[x % 65536] == 48 + carry(x)
                hits += carry(x) == 0
                if interrupt and calls == 149:
                    raise InterruptedError
            n = len(part)
            return dict(total=n, baseline=hits, candidate=n, exact_before=hits,
                        exact_after=n, gains=n-hits, regressions=0)

        while len(records) < 30:
            try:
                advance(xs, spec, records, evaluate, records.append)
            except InterruptedError:
                state = inspect(xs, spec, records)
                assert state["score"] is None and state["completed"] == 140
                if not resume:
                    records.clear()
        return calls, inspect(xs, spec, records)

    clean, restarted, resumed = (simulate(False, False), simulate(False, True),
                                 simulate(True, True))
    assert clean[1] == restarted[1] == resumed[1]
    return clean[0], restarted[0], resumed[0], clean[1]


if __name__ == "__main__":
    import sys
    print(run(controls([], 300, 613), sys.stdin.buffer.read()))
