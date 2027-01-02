"""Read-only diagnostic. No transport, model selection or recovery authority."""
from dataclasses import dataclass
from time import monotonic_ns


@dataclass(frozen=True)
class Observation:
    signal: str
    state: str
    elapsed_ns: int


def _read(read, signal):
    # A trusted adapter handles one fixed endpoint, no redirects, with I/O limits.
    try:
        payload = read(signal)
    except ConnectionRefusedError:
        return "refused"
    except (OSError, ValueError):
        return "unknown"
    if type(payload) is not dict:
        return "unknown"
    if signal in ("router", "fusion"):
        return "ready" if payload.get("status") == "ready" else "unknown"
    models = payload.get("models")
    if type(models) is not list:
        return "unknown"
    if any(type(m) is not dict or type(m.get("name")) is not str
           or not m["name"].strip() for m in models):
        return "unknown"
    return "nonempty" if models else "empty"


def observe(read, *, early=False, notify=None, clock=monotonic_ns):
    """Emit only explicit refusal to a bounded, local, nonblocking sink.

    Results are sequential point observations, never a current readiness gate.
    Each call starts fresh. A failed sink cannot prevent the remaining reads.
    """
    if type(early) is not bool:
        raise ValueError("invalid mode")
    start = clock()
    records = []
    delivered = False

    def check(signal):
        nonlocal delivered
        state = _read(read, signal)
        event = Observation(signal, state, clock() - start)
        records.append(event)
        if signal == "router" and state == "refused" and notify is not None:
            try:
                notify(event)
                delivered = True
            except Exception:
                pass
        return state

    if early:
        check("router")
    for engine in ("A", "B"):
        if check("tags" + engine) in ("empty", "nonempty"):
            check("ps" + engine)
    if not early:
        check("router")
    check("fusion")
    return tuple(records), delivered
