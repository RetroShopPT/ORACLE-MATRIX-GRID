"""Bounded offline timing evidence, in milliseconds. No service interaction."""


def startup_ms(elapsed_ms, events):
    """First reported startup time, or None for insufficient evidence.

    Requires a complete, isolated backend window, ordered by observation,
    normalized by a trusted caller. Reject overlap or missing provenance
    upstream. This does not infer a warm hit or time to first token.
    """
    if type(elapsed_ms) is not int or elapsed_ms <= 0:
        return None
    if type(events) not in (list, tuple) or len(events) not in (3, 4):
        return None
    previous = -1
    for index, row in enumerate(events):
        if type(row) not in (list, tuple) or len(row) != 3:
            return None
        at, kind, value = row
        if type(at) is not int or type(value) is not int or type(kind) is not str:
            return None
        if not previous < at <= elapsed_ms:
            return None
        previous = at
        if index == 0:
            if kind != "start" or value != 0:
                return None
            start = at
        elif index == len(events) - 1:
            if kind != "chat" or value != 200:
                return None
        else:
            if kind != "ready" or value <= 0:
                return None
            # Durations printed to hundredths of a second. Allow rounding.
            origin = at - value
            if not -5 <= origin - start <= 250:
                return None
            if index == 1:
                first_origin, first_duration = origin, value
            elif abs(origin - first_origin) > 10 or value < first_duration:
                return None
    return first_duration

