"""Identify the failing operation, without making a scheduling decision."""

STAGES = ("open_lock", "acquire_byte", "publish")


def observe(stage, operation, records):
    """Wrap a single I/O operation. Keep its result or the original exception."""
    if type(stage) is not str or stage not in STAGES or type(records) is not list:
        raise ValueError("expected a known stage and an in-memory list")
    try:
        return operation()
    except OSError as exc:
        def number(value):
            return value if type(value) is int else None

        records.append(dict(stage=stage, errno=number(exc.errno),
                            winerror=number(getattr(exc, "winerror", None))))
        raise
