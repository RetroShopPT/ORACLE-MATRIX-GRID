"""Pure supervision helpers extracted from the isolated structured competency pilot."""
def assistant_labels(prefix, full, max_target=32, max_sequence=256):
    """Refuse inconsistent chat templates and never supervise the prompt/padding."""
    if list(full[:len(prefix)]) != list(prefix) or not 0 < len(full)-len(prefix) <= max_target or len(full)>max_sequence:
        raise ValueError("invalid assistant suffix or sequence budget")
    return list(full), [-100]*len(prefix)+list(full[len(prefix):])

def pad_training_batch(sequences, pad):
    if not sequences or any(len(x)!=len(y) for x,y in sequences):
        raise ValueError("empty or inconsistent batch")
    width=max(len(x) for x,_ in sequences)
    return (
        [x+[pad]*(width-len(x)) for x,_ in sequences],
        [[1]*len(x)+[0]*(width-len(x)) for x,_ in sequences],
        [y+[-100]*(width-len(y)) for _,y in sequences],
    )

def paired_transitions(before, after, fields=("trace_correct","final_correct")):
    if len(before)!=len(after):
        raise ValueError("unaligned comparison")
    return {
        "gains":{f:sum(not a[f] and b[f] for a,b in zip(before,after)) for f in fields},
        "regressions":{f:sum(a[f] and not b[f] for a,b in zip(before,after)) for f in fields},
    }
