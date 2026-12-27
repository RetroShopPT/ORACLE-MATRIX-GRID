"""Public synthetic controls; no real inference or holdout."""
from itertools import product
import json
from time import perf_counter_ns
from statistics import median

from terminal_control_pairs import run_terminal_control_pairs, CATEGORIES
from paired_run import percentile

# Old EOS/pad: 9. New chat EOS: 8. Other control: 7.
# A baseline with the first chat 8 at a known literal prefix.
B = ((1,8,2,9), (2,8,9), (8,9), (1,7,8,9), (1,9), (1,2), (1,8,8,9))
# Candidate terminal and valid/nonvalid prefixes or no chat terminal.
C = ((1,8,9), (2,8), (8,), (1,7,8), (1,9), (1,2))
# Expected label matrix defined from fixture semantics, not classifier.
E = (
    (0,1,1,1,2,2),
    (1,0,1,1,2,2),
    (1,1,0,1,2,2),
    (1,1,1,1,2,2),
    (3,3,3,3,4,4),
    (3,3,3,3,4,4),
    (0,1,1,1,2,2),
)
CFG = dict(legacy_eos=(9,), chat_eos=8, pad_id=9, budget=8, special_ids=(7,8,9),
           decode=lambda ids:"".join(map(str,ids)), batch_size=4)


def fixture(pairs, paired, *, shuffle=True):
    # Two distinct family copies test independent partitioning.
    cases = [(family,i,j) for family in ("translate","execute") for i,j in pairs]
    rows = [dict(id=str(k),family=f,prompt="synthetic-"+str(k),answer="1")
            for k,(f,i,j) in enumerate(cases)]
    # Only request prompt & ticket enter producer; expected labels not sent.
    payloads = {r["prompt"]:(B[i],C[j]) for r,(_,i,j) in zip(rows,cases)}
    def gen(arm,requests):
        result=[(ticket,payloads[p][0 if arm=="baseline" else 1]) for ticket,p in requests]
        return (list(reversed(result)) if shuffle else result),dict(total_ms=7,first_step_ms=2)
    return run_terminal_control_pairs(rows, gen, lambda:None, paired=paired, **CFG)


def truth(pairs):
    counts={c:0 for c in CATEGORIES}
    for i,j in pairs: counts[CATEGORIES[E[i][j]]] += 1
    return counts


def run(rounds=120):
    pairs=list(product(range(len(B)),range(len(C))))
    exact_cases=0; marginal_unidentifiable=0
    # Every singleton plus two indistinguishable histories with equal
    # marginals and strict score counts but 2 versus 0 exact transitions.
    for pair in pairs:
        old=fixture([pair],False);new=fixture([pair],True)
        assert all(new[k]==v for k,v in old.items())
        assert all(r==truth([pair]) for r in new["chat_terminal_transitions"].values())
        exact_cases+=2
        if old["chat_marginals"]["baseline"]["chat_payload"] and old["chat_marginals"]["candidate"]["chat_terminal"]:
            marginal_unidentifiable+=2
    same=[(0,0),(1,1)]; cross=[(0,1),(1,0)]
    a,b=fixture(same,False),fixture(cross,False)
    assert a==b
    assert fixture(same,True)["chat_terminal_transitions"]!=fixture(cross,True)["chat_terminal_transitions"]
    old=fixture(pairs,False);new=fixture(pairs,True)
    assert all(new[k]==v for k,v in old.items())
    assert all(r==truth(pairs) for r in new["chat_terminal_transitions"].values())
    observations={False:[],True:[]}
    for i in range(rounds):
        for mode in ((False,True) if i%2==0 else (True,False)):
            t=perf_counter_ns(); res=fixture(pairs,mode); observations[mode].append((perf_counter_ns()-t)/1e6)
            assert res==(new if mode else old)
    return dict(synthetic_pair_family_controls=exact_cases, marginal_overlap_prefix_unidentifiable=marginal_unidentifiable,
                indistinguishable_histories_exact_transitions_per_family=[2,0],
                full_batch_pairs=len(pairs)*2, full_batch_exact_counts_per_family=truth(pairs),
                rounds=rounds, ms_per_full_batch={str(mode):dict(p50=round(median(v),6),p95=round(percentile(v,.95),6)) for mode,v in observations.items()},
                all_existing_report_fields_identical=True, model_evaluated=False, training=False)

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
