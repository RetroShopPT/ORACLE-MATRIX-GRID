"""Public synthetic control for a stratified one-bit shift evaluation."""
import json
import subprocess
import sys
from lsr_pairs import carry, controls, compare


def run(binary):
    table = subprocess.check_output([binary], timeout=5)
    if table != bytes(48+carry(x) for x in range(65536)):
        raise ValueError("word reference mismatch")
    # Original synthetic fixture. Distinct words with a constant bit per shard.
    rows = [[(20*i + 2*j + i%2, str(i%2)) for j in range(10)] for i in range(300)]
    blocked = {x for shard in rows for x, _ in shard}
    paired = controls(blocked, len(rows), 407)
    if any(table[x % 65536] != 48+carry(x) for x in paired):
        raise ValueError("pair mismatch")
    result = compare(rows, paired)
    return dict(result, unsigned_words_checked=len(table), distinct_original=len(blocked),
                distinct_paired=len({x % 65536 for x in paired}), admitted=False)


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), sort_keys=True))
