"""Synthetic control. No model calls, no evaluation inputs."""
from swap_pairs import build, diagnose


def check(score, encode, eos, other, pad, noise, count=128):
    valid, invalid, accepted, false = 0, 0, 0, 0
    for i in range(count):
        x = ((11+i) << 16) + 60001-i
        rows = build([x])
        payloads = [tuple(encode(r["answer"])) for r in rows]
        clean = [p+(eos,) for p in payloads]
        for j, p in enumerate(payloads):
            key = "direct_correct" if j == 0 else "assisted_correct"
            for seq, ok in ((p+(eos,), True), (p+(eos,pad,pad), True),
                            (p, False), (p+(other,), False),
                            (p+(other,eos), False), ((noise,)+p+(eos,), False),
                            (p+(eos,noise), False)):
                batch = clean.copy()
                batch[j] = seq
                try:
                    hit = score(x, batch)[key]
                except ValueError:
                    hit = False
                valid += ok
                invalid += not ok
                accepted += ok and hit
                false += not ok and hit
    return dict(valid=valid, invalid=invalid, valid_accepted=accepted, false_accepts=false)


def loose(decode):
    return lambda x, batch: diagnose(x, *(decode(p) for p in batch))


def strict(evidence, decode, eos, pad, specials):
    from swap_terminal import score_triplet

    def score(x, batch):
        pairs = [(r["prompt"], p) for r, p in zip(build([x]), batch, strict=True)]
        return score_triplet(x, pairs, eos=[eos], pad=pad, specials=specials,
                             decode=decode, evidence=evidence)
    return score


if __name__ == "__main__":
    from token_contract import decode_evidence
    encode = lambda s: [int(c) for c in s]
    decode = lambda p: "".join(str(i) for i in p if i<10)
    print(check(loose(decode), encode, 10, 11, 10, 12))
    print(check(strict(decode_evidence, decode, 10, 10, [10,11,12]), encode, 10, 11, 10, 12))
