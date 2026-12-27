"""Private, bounded read-only freeze of report inputs for isolated replay.

Caller must own the existing writer leases, establish a trusted plain tree,
check resources, and protect the resulting private snapshot. No scheduler,
publication, model inference, or authorization of source writes.
"""
from pathlib import Path
import os
import stat
import hashlib
from hourly_membership import ScanError, _identity, _plain, _read_report, _entry_names

def capture_reports(root, *, guard=lambda: None, max_entries=20000,
                    max_total_bytes=128*1024*1024, max_report_bytes=4*1024*1024):
    """Return exact bytes and source mtime; retain missing-report directories.

    A cooperative quiescent tree is required; this is not a global atomic
    snapshot or a defense against a hostile writer. Guard may reject any step.
    No names or payloads are exported by this module.
    """
    if any(type(n) is not int or n<1 for n in
           (max_entries,max_total_bytes,max_report_bytes)):
        raise ValueError("invalid limits")
    root=Path(root)
    rb=root.lstat()
    if not _plain(rb) or not stat.S_ISDIR(rb.st_mode):
        raise ScanError("nonregular_root")
    rows=[]; total=0
    names = _entry_names(root,max_entries)
    for i,name in enumerate(names):
        if i%64==0: guard()
        p=root/name; cb=p.lstat()
        if not _plain(cb): raise ScanError("linked_entry")
        if not stat.S_ISDIR(cb.st_mode): continue
        report=p/"report.json"
        try: before=report.lstat()
        except FileNotFoundError: payload=None; mtime=None
        else:
            if not before.st_ino: raise ScanError("missing_file_identity")
            payload=_read_report(report,before,min(max_report_bytes,max_total_bytes-total))
            mtime=before.st_mtime_ns
            total+=len(payload)
        after=p.lstat()
        if not _plain(after) or _identity(after)!=_identity(cb):
            raise ScanError("directory_changed")
        rows.append((name,payload,mtime))
    guard()
    final_names=_entry_names(root,max_entries)
    ra=root.lstat()
    if set(final_names)!=set(names) or not _plain(ra) or _identity(ra)!=_identity(rb):
        raise ScanError("directory_changed")
    return tuple(sorted(rows))

def materialize_snapshot(rows, destination, *, guard=lambda:None):
    """Create new isolated replay tree. Never reuse an existing destination.

    Preserve exact report bytes and mtimes, so the legacy mtime-filtered
    reference can run on the identical sources. An interrupted tree is not
    usable until this function returns; caller must never treat it as final.
    """
    dest=Path(destination); dest.mkdir(exist_ok=False)
    seen=set()
    for i,(name,payload,mtime) in enumerate(rows):
        if i%64==0: guard()
        if (type(name) is not str or not name or name in (".","..") or
            any(c in name for c in "/\\:") or name.casefold() in seen):
            raise ValueError("unsafe snapshot name")
        seen.add(name.casefold())
        child=dest/name; child.mkdir()
        if payload is None: continue
        p=child/"report.json"
        with p.open("xb") as f: f.write(payload)
        os.utime(p, ns=(mtime,mtime))
        if p.read_bytes()!=payload or p.stat().st_mtime_ns!=mtime:
            raise ScanError("snapshot_readback_mismatch")
    guard()
    return len(rows)
