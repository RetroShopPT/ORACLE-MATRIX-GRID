"""Experimental, read-only Windows resource-user evidence; NOT a lease probe.

No open/write/lock/delete of the observed file; no process termination,
restart, privilege elevation or policy decisions. Restart Manager may report
file users, not byte-range ownership. A blank list never proves availability.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import time
from typing import Callable

MAX_USERS = 128
MORE_DATA = 234


@dataclass(frozen=True)
class ResourceUser:
    pid: int
    start_filetime: int


def _valid_user(user):
    return (type(user) is ResourceUser and type(user.pid) is int
            and 0 < user.pid <= 0xffffffff
            and type(user.start_filetime) is int
            and 0 < user.start_filetime <= 0xffffffffffffffff)


def summarize(before, after, *, code, users, check_identity):
    """Sanitized evidence; explicit uncertainty, including recycled PIDs."""
    result = {"status": "inconclusive", "reported_users": 0,
              "verified_users": 0, "identity_unverified": 0,
              "resource_users": [], "owner_proven": False,
              "lease_available": None, "api_code": code}
    if before is None or after is None or before != after:
        result["status"] = "missing_or_changed"
        return result
    if type(code) is not int or code != 0:
        result["status"] = "api_unavailable"
        return result
    if (type(users) is not list or len(users) > MAX_USERS
            or not all(_valid_user(x) for x in users)
            or len(set(users)) != len(users)
            or len({x.pid for x in users}) != len(users)):
        result["status"] = "invalid_identity_list"
        return result
    result["reported_users"] = len(users)
    for user in users:
        try:
            verified = check_identity(user) is True
        except (OSError, ValueError):
            verified = False
        result["resource_users"].append(
            {"pid": user.pid, "start_filetime": user.start_filetime,
             "identity_verified": verified})
        result["verified_users"] += int(verified)
        result["identity_unverified"] += int(not verified)
    result["status"] = ("no_users_reported" if not users else
                        "resource_users_observed" if result["verified_users"] else
                        "reported_identities_unverified")
    return result


def _file_stamp(path):
    try:
        # lstat avoids following symlinks. Reject reparse points (Windows).
        s = path.lstat()
        if path.is_symlink() or getattr(s, "st_file_attributes", 0) & 0x400:
            return None
        import stat
        if not stat.S_ISREG(s.st_mode):
            return None
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns
    except OSError:
        return None


def collect(path, query: Callable, check_identity: Callable):
    """Dependency injection permits a portable regression test."""
    p = Path(path)
    start = time.perf_counter_ns()
    before = _file_stamp(p)
    code, users = (-1, [])
    if before is not None:
        try:
            code, users = query(p)
        except OSError as exc:
            code, users = getattr(exc, "winerror", None) or -1, []
    result = summarize(before, _file_stamp(p), code=code, users=users,
                       check_identity=check_identity)
    result["elapsed_ms"] = (time.perf_counter_ns()-start)/1e6
    return result


def _windows_types():
    if os.name != "nt":
        raise OSError("requires Windows")
    import ctypes as c
    from ctypes import wintypes as w

    class Unique(c.Structure):
        _fields_ = [("pid", w.DWORD), ("start", w.FILETIME)]

    class Info(c.Structure):
        _fields_ = [("process", Unique), ("app_name", w.WCHAR*256),
                    ("service_name", w.WCHAR*64), ("app_type", c.c_int),
                    ("app_status", w.ULONG), ("ts_session", w.DWORD),
                    ("restartable", w.BOOL)]
    return c, w, Info


def _ticks(ft):
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


def windows_query(path):
    """Exactly one registered path; never calls RmShutdown or RmRestart."""
    c, w, Info = _windows_types()
    dll = c.WinDLL("Rstrtmgr.dll", use_last_error=True)
    start, register, get, end = (dll.RmStartSession, dll.RmRegisterResources,
                                 dll.RmGetList, dll.RmEndSession)
    start.argtypes = [c.POINTER(w.DWORD), w.DWORD, w.LPWSTR]
    register.argtypes = [w.DWORD, w.UINT, c.POINTER(w.LPCWSTR), w.UINT,
                         c.c_void_p, w.UINT, c.c_void_p]
    get.argtypes = [w.DWORD, c.POINTER(w.UINT), c.POINTER(w.UINT),
                    c.POINTER(Info), c.POINTER(w.DWORD)]
    end.argtypes = [w.DWORD]
    for f in (start, register, get, end):
        f.restype = w.DWORD
    handle, key = w.DWORD(), c.create_unicode_buffer(33)
    rc = start(c.byref(handle), 0, key)
    if rc:
        return rc, []
    result = (-1, [])
    try:
        resource = (w.LPCWSTR*1)(str(path.absolute()))
        rc = register(handle, 1, resource, 0, None, 0, None)
        if rc:
            result = (rc, [])
        else:
            # One sizing query and at most two bounded retrieval attempts.
            needed, count, reasons = w.UINT(), w.UINT(), w.DWORD()
            rc = get(handle, c.byref(needed), c.byref(count), None,
                     c.byref(reasons))
            result = (rc, [])
            if rc == 0 and (count.value or needed.value):
                result = (-2, [])
            for _ in range(2):
                if rc != MORE_DATA:
                    break
                if not 0 < needed.value <= MAX_USERS:
                    result = (-3, [])
                    break
                cap = needed.value
                arr = (Info*cap)()
                count = w.UINT(cap)
                rc = get(handle, c.byref(needed), c.byref(count), arr,
                         c.byref(reasons))
                result = (rc, [])
                if rc == 0:
                    if count.value > cap:
                        result = (-2, [])
                    else:
                        result = (0, [ResourceUser(x.process.pid,
                                                   _ticks(x.process.start))
                                      for x in arr[:count.value]])
                    break
    finally:
        cleanup = end(handle)
    return (cleanup, []) if cleanup else result


def windows_identity(user):
    """Check exact PID + FILETIME, never just PID or app name."""
    c, w, _ = _windows_types()
    dll = c.WinDLL("kernel32", use_last_error=True)
    op, times, close = dll.OpenProcess, dll.GetProcessTimes, dll.CloseHandle
    op.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    op.restype = w.HANDLE
    times.argtypes = [w.HANDLE] + [c.POINTER(w.FILETIME)]*4
    times.restype = w.BOOL
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL
    handle = op(0x1000, False, user.pid)  # QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        a, b, d, e = (w.FILETIME() for _ in range(4))
        return bool(times(handle, c.byref(a), c.byref(b), c.byref(d),
                          c.byref(e))) and _ticks(a) == user.start_filetime
    finally:
        close(handle)


def observe_windows(path):
    return collect(path, windows_query, windows_identity)
