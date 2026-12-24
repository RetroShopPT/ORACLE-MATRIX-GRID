"""Only stage the pinned, official CUDA NVML header into an isolated toolkit.

No installation of drivers, DLLs, executable code, or global environment changes.
Run under the existing build and CUDA-stage locks; never while a build is active.
"""
from pathlib import Path
import hashlib
import io
import os
import tempfile
import urllib.request
import zipfile

BASE = "https://developer.download.nvidia.com/compute/cuda/redist/"
ARCHIVE = "cuda_nvml_dev-windows-x86_64-12.9.79-archive.zip"
RELATIVE = "cuda_nvml_dev/windows-x86_64/" + ARCHIVE
SHA256 = "1894b70c5487a739c740929263fa3fbca80e53790647abc02b74eac024b97be8"
SIZE = 144955
MEMBER = ARCHIVE.removesuffix(".zip") + "/include/nvml.h"
HEADER_SIZE = 703863


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified_header(data, expected_sha=SHA256, expected_size=SIZE,
                    member=MEMBER, header_size=HEADER_SIZE):
    if len(data) != expected_size or sha(data) != expected_sha:
        raise ValueError("archive_integrity")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        matches = [i for i in archive.infolist() if i.filename == member]
        if len(matches) != 1 or matches[0].is_dir() or matches[0].file_size != header_size:
            raise ValueError("header_member")
        # No path extraction: only copy bytes of the exact named member.
        with archive.open(matches[0]) as stream:
            header = stream.read(header_size + 1)
        if len(header) != header_size:
            raise ValueError("header_size")
    return header


def install_once(path, data):
    """Atomic no-clobber publication in an already existing directory."""
    if path.is_symlink():
        raise ValueError("symlink_target")
    if path.exists():
        if not path.is_file() or path.read_bytes() != data:
            raise ValueError("existing_target_conflict")
        return False
    fd, temp = tempfile.mkstemp(prefix=".nvml-stage-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # Hard link atomically fails if the destination now exists.
        os.link(temp, path)
        return True
    finally:
        os.unlink(temp)


def stage(profile):
    profile = Path(profile)
    archive_path = profile / "cuda-redist-12.9.1" / ARCHIVE
    header_path = profile / "cuda-toolkit-12.9.1" / "include" / "nvml.h"
    if archive_path.is_symlink() or header_path.is_symlink():
        raise ValueError("symlink_target")
    if archive_path.exists():
        data = archive_path.read_bytes()
    else:
        with urllib.request.urlopen(BASE + RELATIVE, timeout=30) as response:
            if response.geturl() != BASE + RELATIVE:
                raise ValueError("unexpected_redirect")
            data = response.read(SIZE + 1)
    header = verified_header(data)
    if header_path.exists() and header_path.read_bytes() != header:
        raise ValueError("existing_header_conflict")
    archive_created = install_once(archive_path, data)
    header_created = install_once(header_path, header)
    if sha(header_path.read_bytes()) != sha(header):
        raise ValueError("header_readback")
    return {"archive_sha256": sha(data), "archive_bytes": len(data),
            "header_sha256": sha(header), "header_bytes": len(header),
            "archive_created": archive_created, "header_created": header_created,
            "license_retained_in_archive": True,
            "driver_or_dll_changed": False}
