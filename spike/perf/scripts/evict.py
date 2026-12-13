"""Page-cache eviction and cache-share check for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-009).

Cold-cache runs evict the data files only (README section 9.2): ``fdatasync`` and then
``posix_fadvise(POSIX_FADV_DONTNEED)`` on every file, without root rights; runtimes and libraries stay cached.
The cached share is measured with ``mincore`` (pages resident in the page cache / pages of the files).
Warm runs read every file once, sequentially, to the end.

Library use (launcher): ``data_files``, ``evict``, ``preread``, ``cached_share``.

CLI (ACC-009), with the pinned CPython:

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/evict.py [--preread] [--check-only] PATH...

PATH is a dataset directory (its ``nodes/*.jsonl`` and ``edges/*.jsonl``) or a file. Prints the cached share
before and after (and after the pre-read with ``--preread``); exit code 1 if the share after eviction is 1 % or
more. Standard library only (ctypes for ``mmap``/``mincore``, which the ``mmap`` module does not expose).
"""

import argparse
import ctypes
import ctypes.util
import json
import mmap
import os
import sys
import time
from collections.abc import Iterable
from pathlib import Path

PAGE = os.sysconf("SC_PAGE_SIZE")
_libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
_libc.mmap.restype = ctypes.c_void_p
_libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
_libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
_libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_ubyte)]
MAP_FAILED = ctypes.c_void_p(-1).value


def data_files(path: Path) -> list[Path]:
    """The shard files of a dataset directory (or run copy), or the path itself if it is a file."""
    if path.is_file():
        return [path]
    return sorted(path.glob("nodes/*.jsonl")) + sorted(path.glob("edges/*.jsonl"))


def resident_pages(path: Path) -> tuple[int, int]:
    """(resident pages, total pages) of one file, from mincore on a shared read-only mapping."""
    size = path.stat().st_size
    if size == 0:
        return 0, 0
    pages = (size + PAGE - 1) // PAGE
    fd = os.open(path, os.O_RDONLY)
    try:
        addr = _libc.mmap(None, size, mmap.PROT_READ, mmap.MAP_SHARED, fd, 0)
        if addr in (None, MAP_FAILED):
            err = ctypes.get_errno()
            raise OSError(err, f"mmap {path}: {os.strerror(err)}")
        try:
            vec = (ctypes.c_ubyte * pages)()
            if _libc.mincore(addr, size, vec) != 0:
                err = ctypes.get_errno()
                raise OSError(err, f"mincore {path}: {os.strerror(err)}")
            return sum(b & 1 for b in vec), pages
        finally:
            _libc.munmap(addr, size)
    finally:
        os.close(fd)


def cached_share(files: Iterable[Path]) -> float:
    """Fraction (0 to 1) of the files' pages that are in the page cache; 0 for no data."""
    resident = total = 0
    for f in files:
        r, t = resident_pages(f)
        resident += r
        total += t
    return resident / total if total else 0.0


def evict(files: Iterable[Path]) -> None:
    """fdatasync, then POSIX_FADV_DONTNEED on every file (data files only; no root needed)."""
    for f in files:
        fd = os.open(f, os.O_RDONLY)
        try:
            os.fdatasync(fd)
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)


def preread(files: Iterable[Path]) -> int:
    """Read every file once, sequentially, to the end; returns the bytes read."""
    total = 0
    buf = bytearray(1 << 20)
    view = memoryview(buf)
    for f in files:
        with open(f, "rb", buffering=0) as fh:
            while n := fh.readinto(view):
                total += n
    return total


def main() -> int:
    """Command-line entry point (ACC-009 evidence)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path, help="dataset directories or files")
    parser.add_argument("--preread", action="store_true", help="read all files first (shows a warm cache)")
    parser.add_argument("--check-only", action="store_true", help="only report the cached share")
    args = parser.parse_args()
    files = [f for p in args.paths for f in data_files(p)]
    if not files:
        print("evict: no data files found", file=sys.stderr)
        return 2
    report: dict[str, object] = {
        "host": os.environ.get("GRAPHMGR_SPIKE_HOST"),
        "files": len(files),
        "bytes": sum(f.stat().st_size for f in files),
    }
    if args.preread:
        preread(files)
    report["share_before"] = round(cached_share(files), 6)
    if not args.check_only:
        t = time.monotonic()
        evict(files)
        report["evict_ms"] = round((time.monotonic() - t) * 1000, 3)
        report["share_after"] = round(cached_share(files), 6)
    print(json.dumps(report))
    return 0 if args.check_only or report["share_after"] < 0.01 else 1


if __name__ == "__main__":
    sys.exit(main())
