"""Public synthetic template contract fixture comparison, not inference."""
import json
import statistics
import time
from test_chat_eos_qualification import qualification, LEGACY, EOS, PAD, SPECIALS

CASES = (
    ("valid", True),
    ("no_close", False), ("wrong_close", False), ("nonwhite_tail", False),
    ("duplicate_terminal", False), ("altered_literal", False), ("prefix_mismatch", False),
    ("bad_prompt_ids", False), ("bad_full_ids", False), ("late_failure", False),
)
def baseline(_mode):
    # Prior metadata-only condition: legacy + tokenizer declarations and
    # membership of EOS within the special IDs. No observed assistant close.
    return LEGACY in SPECIALS and EOS in SPECIALS and EOS != PAD

def candidate(mode):
    return qualification(mode).qualified

def run(rounds=120):
    counts={n:{"cases":len(CASES),"correct":0,"false_accept":0,"false_reject":0}
            for n in ("baseline","candidate")}
    methods={"baseline":baseline,"candidate":candidate}
    for n,fn in methods.items():
        for mode,expected in CASES:
            predicted=fn(mode)
            counts[n]["correct"]+=int(predicted==expected)
            counts[n]["false_accept"]+=int(predicted and not expected)
            counts[n]["false_reject"]+=int(not predicted and expected)
    samples={n:[] for n in methods}
    for i in range(rounds):
        order=tuple(methods) if i%2==0 else tuple(reversed(methods))
        for n in order:
            t=time.perf_counter_ns()
            [methods[n](mode) for mode,_ in CASES]
            samples[n].append((time.perf_counter_ns()-t)/1e6)
    return {"scope":"synthetic metadata qualification; no model", "counts":counts,
            "rounds":rounds,"ms_per_fixture_set":{n:{"p50":round(statistics.median(v),6),
              "p95":round(sorted(v)[(len(v)*95+99)//100-1],6)} for n,v in samples.items()}}

if __name__=="__main__":print(json.dumps(run(),sort_keys=True))
