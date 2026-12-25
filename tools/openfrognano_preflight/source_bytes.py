"""Offline byte verification for the immutable official conversion input set.

The caller supplies an existing resource/ownership gate; no converter, download
or model is executed here. A verified subset never authorizes conversion.
"""
from pathlib import Path
import hashlib
import json
import os
import stat
from contextlib import contextmanager, ExitStack

from source_lineage import PINS, REVISIONS

CHUNK = 1024 * 1024

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def plain_stat(path, directory=False):
    st = path.lstat()
    require(not getattr(st, "st_file_attributes", 0) & 0x400, "reparse")
    require(stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode), "file_type")
    if not directory:
        require(st.st_nlink == 1, "hardlink")
    return st

def stamp(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            st.st_mode, st.st_nlink, getattr(st, "st_file_attributes", 0))

def same_open_identity(path_stat, handle_stat, windows=None):
    """Use same-API timestamps for stability; Windows lstat/fstat ctime may differ."""
    a, b = stamp(path_stat), stamp(handle_stat)
    if windows is None:
        windows = os.name == "nt"
    if windows:
        # lstat/fstat disagree on ctime for freshly created NTFS files.
        # Both path and handle ctime remain independently checked pre/post.
        a, b = a[:4] + a[5:], b[:4] + b[5:]
    return a == b

def valid_name(name):
    return (isinstance(name, str) and bool(name) and Path(name).name == name
            and "/" not in name and "\\" not in name and ":" not in name
            and name not in {".", ".."})

def verify_file(root, name, pin, allowed):
    require(allowed(), "gate")
    require(valid_name(name), "filename")
    size, alg, expected = pin
    require(type(size) is int and size >= 0 and alg in {"sha256", "git-blob-sha1"}, "pin")
    root = Path(root)
    plain_stat(root, directory=True)
    path = root / name
    before = plain_stat(path)
    require(before.st_size == size, "size")
    h = hashlib.sha256() if alg == "sha256" else hashlib.sha1()
    if alg == "git-blob-sha1":
        h.update(f"blob {size}\0".encode("ascii"))
    total = 0
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as f:
        opened = os.fstat(f.fileno())
        require(same_open_identity(before, opened), "file_changed")
        while True:
            require(allowed(), "gate")
            block = f.read(CHUNK)
            if not block:
                break
            total += len(block)
            require(total <= size, "size")
            h.update(block)
        require(stamp(os.fstat(f.fileno())) == stamp(opened), "file_changed")
    require(allowed(), "gate")
    require(stamp(plain_stat(path)) == stamp(before), "file_changed")
    require(total == size and h.hexdigest() == expected, "digest")
    return total

@contextmanager
def windows_read_guard(path, directory=False):
    """Keep a Win32 handle denying WRITE and DELETE sharing until exit.

    No privileges, global locks, or service changes. Windows rejects an
    incompatible existing open or writable mapping. Not a post-close seal.
    """
    import ctypes
    from ctypes import wintypes
    require(os.name == "nt", "windows_guard_unavailable")
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create = k32.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                       wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                       wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    close = k32.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    GENERIC_READ, FILE_READ_ATTRIBUTES = 0x80000000, 0x80
    FILE_SHARE_READ, FILE_SHARE_WRITE, OPEN_EXISTING = 1, 2, 3
    OPEN_REPARSE_POINT, BACKUP_SEMANTICS = 0x00200000, 0x02000000
    plain_stat(path, directory=directory)
    # Directory metadata may be written by unrelated legitimate processes;
    # only deny deletion/rename here. Every input file denies both.
    access = FILE_READ_ATTRIBUTES if directory else GENERIC_READ
    sharing = FILE_SHARE_READ | (FILE_SHARE_WRITE if directory else 0)
    flags = OPEN_REPARSE_POINT | (BACKUP_SEMANTICS if directory else 0)
    handle = create(str(path.absolute()), access, sharing, None, OPEN_EXISTING, flags, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Keep the existing reparse/type/nlink policy, even for a raced open.
        plain_stat(path, directory=directory)
        yield
    finally:
        if not close(handle):
            raise ctypes.WinError(ctypes.get_last_error())

@contextmanager
def source_guard(root, pins, allowed):
    """On Windows, hold all declared inputs for the complete verification.

    Other platforms retain the previous stat/hash verification and need
    cooperative external writer exclusion. No guarantee after context exit.
    """
    root = Path(root)
    require(all(valid_name(n) for n in pins), "filename")
    require(allowed(), "gate")
    with ExitStack() as stack:
        if os.name == "nt":
            stack.enter_context(windows_read_guard(root, directory=True))
            require(set(p.name for p in root.iterdir()) == set(pins), "snapshot_members")
            for name in sorted(pins):
                require(allowed(), "gate")
                stack.enter_context(windows_read_guard(root / name))
        require(allowed(), "gate")
        yield

def verify_set(root, pins, allowed):
    """Exact flat directory; keep Windows deny-write handles through the scan."""
    with source_guard(root, pins, allowed):
        return _verify_set(root, pins, allowed)

def _verify_set(root, pins, allowed):
    """Existing streaming digest and metadata checks, under the source guard."""
    require(allowed(), "gate")
    root = Path(root)
    before = plain_stat(root, directory=True)
    require(set(p.name for p in root.iterdir()) == set(pins), "snapshot_members")
    initial = {name: stamp(plain_stat(root/name)) for name in pins}
    count = 0
    for name in sorted(pins):
        count += verify_file(root, name, pins[name], allowed)
    require(allowed(), "gate")
    require(stamp(plain_stat(root, directory=True)) == stamp(before), "directory_changed")
    require(set(p.name for p in root.iterdir()) == set(pins), "snapshot_members")
    require({name: stamp(plain_stat(root/name)) for name in pins} == initial, "snapshot_changed")
    return count

def verify_official(root, allowed):
    total = verify_set(root, PINS, allowed)
    return {"source_revision": REVISIONS[-1], "files_verified": len(PINS),
            "bytes_verified": total, "source_files_locally_verified": True,
            "converter_executed": False, "inference_approved": False}

def unique_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate_json")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs)

def inspect_metadata(config_raw, index_raw):
    """Only call with separately hash-verified input bytes."""
    cfg = unique_json(config_raw)
    idx = unique_json(index_raw)
    require(isinstance(cfg, dict) and cfg.get("architectures") == ["Qwen3_5ForConditionalGeneration"],
            "architecture")
    require("auto_map" not in cfg, "remote_code_map")
    text_cfg = cfg.get("text_config")
    require(isinstance(text_cfg, dict) and "auto_map" not in text_cfg, "text_config")
    w = idx.get("weight_map") if isinstance(idx, dict) else None
    shards = {name for name in PINS if name.endswith(".safetensors")}
    require(isinstance(w, dict) and bool(w) and all(isinstance(v, str) for v in w.values())
            and set(w.values()) == shards, "index_shards")
    return {"architecture": cfg["architectures"][0], "tensor_index_entries": len(w),
            "shards_referenced": len(shards), "auto_map_present": False}
