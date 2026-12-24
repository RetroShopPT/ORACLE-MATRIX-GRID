"""Experimental, pure one-shot admission policy. No scheduler, I/O or lock ownership.

All times are integral monotonic seconds in the same boot/session epoch.
An existing authorized coordinator must issue and cancel the request. A caller
must check under the existing exclusive lease, at the *new-batch* boundary.
This module is deliberately not imported by the production scheduler.
"""
from dataclasses import dataclass
import re

MAX_WAIT = 300
GRACE = 5
_ID = re.compile(r"[a-zA-Z0-9_-]{1,64}\Z", re.ASCII)


@dataclass(frozen=True)
class Window:
    request_id: str
    epoch: str
    issued: int
    target: int

    def valid(self) -> bool:
        return (
            type(self.request_id) is str and _ID.fullmatch(self.request_id) is not None
            and type(self.epoch) is str and _ID.fullmatch(self.epoch) is not None
            and type(self.issued) is int and type(self.target) is int
            and 0 <= self.issued < self.target <= self.issued + MAX_WAIT
        )


def training_should_defer(window: Window | None, *, now: int, epoch: str,
                          gates_clear: bool, lease_held: bool,
                          cancelled: bool = False, consumed: bool = False) -> bool:
    """Only advise skipping a new batch, never stop one or acquire a lease.

    Invalid, missing, expired, wrong-epoch, cancelled or consumed requests
    do not reserve resources. Independent gates still apply regardless of
    this result. The caller must not renew automatically.
    """
    if lease_held is not True:
        raise ValueError("check only inside the existing lease")
    return (
        isinstance(window, Window) and window.valid()
        and type(now) is int and type(epoch) is str and window.epoch == epoch
        and gates_clear is True and cancelled is False and consumed is False
        and window.issued <= now <= window.target + GRACE
    )


def evaluation_authorized(window: Window | None, *, now: int, epoch: str,
                          gates_clear: bool, lease_held: bool,
                          cancelled: bool = False, consumed: bool = False) -> bool:
    """The reservation is NOT a lease; all existing gates remain mandatory."""
    return (
        lease_held is True
        and isinstance(window, Window) and window.valid()
        and type(now) is int and type(epoch) is str and window.epoch == epoch
        and gates_clear is True and cancelled is False and consumed is False
        and window.target <= now <= window.target + GRACE
    )
