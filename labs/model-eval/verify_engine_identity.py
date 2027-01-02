"""Recheck a pinned local model around payload verification.

No engine startup, network or lease acquisition here. The caller must supply
a guarded, bounded catalog reader for the same local engine and own the
existing lease. Retry only a timeout, never a conflicting identity.
"""
import re
from verify_ollama_manifest import verify

_DIGEST = re.compile(r"[0-9a-f]{64}")


def pinned_catalog(read_catalog, name, pin, guard):
    """Allow one transient timeout, guarding every attempt and result."""
    if not isinstance(pin, str) or not _DIGEST.fullmatch(pin):
        raise ValueError("invalid pinned digest")
    for attempt in range(2):
        guard()
        try:
            catalog = read_catalog()
        except TimeoutError:
            if attempt:
                raise
            continue
        guard()
        if type(catalog) is not dict or type(catalog.get("models")) is not list:
            raise ValueError("malformed catalog")
        if any(type(x) is not dict for x in catalog["models"]):
            raise ValueError("malformed catalog entry")
        entries = [x for x in catalog["models"] if x.get("name") == name]
        if len(entries) != 1 or entries[0].get("digest") != pin:
            raise ValueError("ambiguous, missing or changed engine tag")
        return attempt + 1
    raise AssertionError("unreachable")


def verify_engine_identity(store, model, tag, pin, read_catalog, guard):
    """Verify once, with guarded pre/post identity readings.

    A completed payload hash is not an admission result until the final
    catalog check succeeds. A retry never rehashes the payload and never
    hides a changed digest. No persistent cache of verified blob hashes.
    """
    if not callable(guard) or not callable(read_catalog):
        raise ValueError("live guard and bounded reader required")
    name = f"{model}:{tag}"
    before = pinned_catalog(read_catalog, name, pin, guard)
    info = verify(store, model, tag, pin, guard)
    after = pinned_catalog(read_catalog, name, pin, guard)
    guard()
    return dict(info, catalog_attempts_before=before, catalog_attempts_after=after)
