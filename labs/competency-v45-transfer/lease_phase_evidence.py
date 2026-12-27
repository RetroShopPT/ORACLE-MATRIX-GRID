"""Optional, passive classification of an acquisition exception.

Callers must review and pin the lock implementation before supplying the
absolute source-line map. No lock is opened, retried or released here.
"""
from types import FunctionType

PHASES = frozenset({"path_check", "file_open", "byte_lock", "flock"})

def acquisition_phase(error, lock_impl, phase_lines):
    """Report the observed call site, not its cause or the lock owner."""
    if not isinstance(error, OSError) or not isinstance(lock_impl, FunctionType):
        return "unknown"
    if type(phase_lines) is not dict or not phase_lines:
        return "unknown"
    code = lock_impl.__code__
    valid = {line for _, _, line in code.co_lines() if line is not None}
    if any(type(n) is not int or n not in valid or type(p) is not str
           or p not in PHASES for n, p in phase_lines.items()):
        return "unknown"
    matched = []
    tb = error.__traceback__
    while tb is not None:
        if tb.tb_frame.f_code is code:
            matched.append(tb.tb_lineno)
        tb = tb.tb_next
    if len(matched) != 1:
        return "unknown"
    return phase_lines.get(matched[0], "unknown")
