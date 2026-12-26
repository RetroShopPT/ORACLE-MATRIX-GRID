"""Experimental, fail-closed evaluation preflight; no scheduler or lock policy."""
import hashlib
import re
from contextlib import ExitStack, contextmanager


class PinError(ValueError):
    """Sanitized artifact verification failure."""


class LeaseUnavailable(RuntimeError):
    """An acquisition failed, not a diagnosis of the lock owner's state."""
    def __init__(self, label, error):
        self.label = label
        self.errno = error.errno
        super().__init__(f"lease_unavailable:{label}:{self.errno}")


def validate_sha256(expected):
    if not isinstance(expected, str) or re.fullmatch(r"[a-f0-9]{64}", expected) is None:
        raise PinError("invalid_sha256_pin")


def verify_pin(path, expected, *, max_bytes=64 * 1024 * 1024):
    """Hash a bounded artifact; do not disclose the path or its contents."""
    validate_sha256(expected)
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError("invalid_byte_budget")
    if path.is_symlink() or not path.is_file():
        raise PinError("artifact_unavailable")
    h = hashlib.sha256()
    count = 0
    try:
        with path.open("rb") as f:
            while chunk := f.read(min(65536, max_bytes - count + 1)):
                count += len(chunk)
                if count > max_bytes:
                    raise PinError("artifact_exceeds_budget")
                h.update(chunk)
    except OSError:
        raise PinError("artifact_unavailable") from None
    if h.hexdigest() != expected:
        raise PinError("artifact_pin_mismatch")
    return count


@contextmanager
def labeled_leases(specs, acquire):
    """Delegate acquisition to the existing lock factory; unwind partial leases.

    Labels must be simple public categories. Only acquisition OSError is
    wrapped; evaluation and release errors retain their original semantics.
    """
    specs = tuple(specs)
    labels = [label for label, _ in specs]
    if not labels or any(not isinstance(s, str) or re.fullmatch(r"[a-z][a-z0-9_]{0,31}", s) is None for s in labels):
        raise ValueError("invalid_lease_label")
    if len(set(labels)) != len(labels):
        raise ValueError("duplicate_lease_label")
    with ExitStack() as stack:
        for label, path in specs:
            try:
                stack.enter_context(acquire(path))
            except OSError as err:
                raise LeaseUnavailable(label, err) from None
        yield


@contextmanager
def verified_leases(pins, specs, acquire):
    """Fail before acquisition on bad static pins; revalidate after ownership.

    Inputs are expected to live in an isolated, trusted directory, and all
    writers must honor the same locks. This is not a hostile-filesystem sandbox.
    """
    pins = tuple(pins)
    if not pins:
        raise ValueError("missing_pins")
    for path, digest in pins:
        verify_pin(path, digest)
    with labeled_leases(specs, acquire):
        for path, digest in pins:
            verify_pin(path, digest)
        yield
