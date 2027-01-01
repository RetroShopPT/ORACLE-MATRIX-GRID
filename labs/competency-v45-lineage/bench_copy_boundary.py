"""Generate deterministic token streams to exercise both EOS configurations."""
from collections import Counter
from copy_boundary import compare, controls, stop_ids
from token_contract import decode_evidence
from swap_stop_audit import observe


def run():
    rows = controls(range(1000, 1128), ())
    mapping = {row["prompt"]: int(row["answer"]) for row in rows}
    totals = Counter()

    def generate(variant, mode, prompts):
        ids = stop_ids(mode, [10], 11, {10, 11, 12})
        answers = []
        for prompt in prompts:
            value = mapping[prompt]
            digits = list(map(int, str(value)))
            # The first four cases isolate clean endings, a missing EOS and
            # an embedded control. Cases 4 and 5 (zero-based) contain wrong numbers.
            streams = [digits+[10], digits+[11, 9, 10], digits, [12]+digits+[11],
                       digits+[8, 11], digits+[9, 10], digits+[10, 10], digits+[11]]
            raw = streams[value % len(streams)]
            sequence = []
            for token in raw:
                sequence.append(token)
                if token in ids:
                    break
            sequence += [10] * (8-len(sequence)) if sequence[-1] in ids else []
            ev, _ = observe(sequence, ids, 10, 8, {10, 11, 12},
                            lambda x: "".join(map(str, x)), tokenizer_eos=11,
                            evidence=decode_evidence, counts=totals)
            answers.append(ev)
        return answers, {"total_ms": 1, "first_step_ms": 1}

    result = compare(rows, generate, lambda: None)
    for s in result.values():
        if s["original"]["counts"] != {"exact": 32, "wrong": 16, "incomplete": 80}:
            raise AssertionError("baseline changed")
        if s["dual"]["counts"] != {"exact": 64, "wrong": 32, "incomplete": 32}:
            raise AssertionError("unexpected dual outcome")
        if s["changes"] != {"same": 96, "gain": 32}:
            raise AssertionError("pair mismatch")
    if sum(totals.values()) != 512:
        raise AssertionError("unaccounted suffix")
    return result["baseline"]["changes"], totals


if __name__ == "__main__":
    print(run())
