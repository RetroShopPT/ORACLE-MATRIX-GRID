"""Synthetic differential check using the transfer lab on PYTHONPATH."""
from collections import Counter
from itertools import product
from swap_stop_audit import observe
from token_contract import decode_evidence


def check():
    counts = Counter()
    before = Counter()
    rejected = 0
    for length in range(1, 5):
        for suffix in product((1, 2, 10, 11, 12), repeat=length):
            args = (suffix, [10], 10, 4, (10, 11, 12), str)
            try:
                original = decode_evidence(*args)
            except ValueError:
                original = None
                rejected += 1
            try:
                result = observe(*args, tokenizer_eos=11, evidence=decode_evidence, counts=counts)
            except ValueError:
                result = None
            if result != original:
                raise AssertionError("decoder outcome changed")
            if original is not None:
                before[original[0]["complete"]] += 1
    if sum(counts.values()) != sum(before.values()) or counts["generation_eos/clean"] != before[True]:
        raise AssertionError("inconsistent totals")
    return dict(rejected=rejected, baseline=dict(before), joint=dict(counts))


if __name__ == "__main__":
    print(check())
