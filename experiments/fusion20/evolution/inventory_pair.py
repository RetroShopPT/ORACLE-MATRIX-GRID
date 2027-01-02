"""Finite two-request diagnostic. Does not decide health or trigger recovery."""


def pair_bounds(rows, end_slack, duration_slack):
    """Tight union and overlap extrema for two independently bounded spans.

    Each (end, duration) supplies lower limits in integer milliseconds. Both
    slacks are inclusive upward uncertainties shared by the two rows.
    Require distinct completed events and a common stable clock upstream.
    """
    if type(rows) not in (tuple, list) or len(rows) != 2:
        return None
    if any(type(x) is not int or x < 0 for x in (end_slack, duration_slack)):
        return None
    for row in rows:
        if type(row) not in (tuple, list) or len(row) != 2:
            return None
        if any(type(x) is not int for x in row) or row[1] <= 0:
            return None
    (first, a), (second, b) = rows
    gap = second - first
    left, right = gap - end_slack, gap + end_slack
    near = min(right, max(left, 0))

    def overlap(x, y, offset):
        # First span [-x, 0), second [offset-y, offset).
        return max(0, min(0, offset) - max(-x, offset - y))

    def least(x, y):
        return min(overlap(x, y, left), overlap(x, y, right))

    # Extending either span leftward can only add to either measure.
    # For fixed lengths, overlap peaks at gap zero and drops on either side.
    longest_a, longest_b = a + duration_slack, b + duration_slack
    union = (a + b - overlap(a, b, near),
             longest_a + longest_b - least(longest_a, longest_b))
    shared = (least(a, b), overlap(longest_a, longest_b, near))
    return union, shared
