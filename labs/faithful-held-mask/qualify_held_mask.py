"""Validate the aggregate witness output, not raw CPU timing or runtime correctness."""
import re

N, LOWER, CONTROL = 3584, 3136, 448
HEADER = "total sync moira raw qualified edge_only edge_or_level ack_enabled ack_good".split()
DETAIL = "lower moira musashi unchanged moira_control musashi_control".split()


def read_line(text, fields):
    pattern = " ".join(re.escape(key) + r"=(0|[1-9][0-9]*)" for key in fields)
    matches = [re.fullmatch(pattern, line) for line in text.splitlines()
               if line.startswith(fields[0] + "=")]
    if len(matches) != 1 or matches[0] is None:
        raise ValueError(f"invalid or ambiguous {fields[0]} summary")
    return dict(zip(fields, map(int, matches[0].groups())))


def verify(text, mode, exit_code):
    if type(mode) is not int or mode not in (0, 1) or type(exit_code) is not int or exit_code != 0:
        raise ValueError("unqualified mode/exit")
    h = read_line(text, HEADER)
    d = read_line(text, DETAIL)
    expected_h = dict(total=N, sync=N, moira=N, raw=LOWER if mode else 0,
                      qualified=N if mode else CONTROL, edge_only=CONTROL,
                      edge_or_level=N, ack_enabled=mode, ack_good=N if mode else 0)
    expected_d = dict(lower=LOWER, moira=LOWER, musashi=LOWER if mode else 0,
                      unchanged=CONTROL, moira_control=CONTROL, musashi_control=CONTROL)
    if h != expected_h or d != expected_d:
        raise ValueError("witness mismatch; keep conservative rejection")
    return {"summary": h, "groups": d}


def compare(before, after, before_exit, after_exit):
    a = verify(before, 0, before_exit)
    b = verify(after, 1, after_exit)
    return dict(baseline=a, candidate=b, unique_scenarios=N,
                gained_reference_matches=b["summary"]["qualified"]-a["summary"]["qualified"],
                runtime_corrected=False, model_weight_gain=False)
