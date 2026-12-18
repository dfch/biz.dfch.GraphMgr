"""``bench.py check-identity <dataset_dir>...``: untimed byte-identity check outside the matrix (FEAT feat-2-spike-py,
REQ-009; spike/perf/README.md 5, 9.4).

M3 does not run at s10k and s100k, so its byte-identity check (README 9.4, run 1 of the M3 job, sample list) is
extended by this command, run like ``scripts/check_sql.py`` with both interpreters over every shard of every s10k and
s100k dataset: on the GIL build with orjson (``cpython-st``), on the free-threaded build with stdlib ``json``
(``cpython-ft-st``). Per shard: parse every line with the serializer's parser, serialize the shard from memory with
the M3 serializer (``bench_store.serializer_of``) and compare with the file bytes. Reads only; writes nothing.

Exit code 0 if every shard of every dataset is byte-identical, 1 on a mismatch or an unreadable dataset, 2 for a
usage error.
"""

import os
import sys
import time

from bench_m3 import first_difference
from bench_store import parse_shard, serializer_of, shard_files

# Mismatches printed per dataset (the count is always printed).
MAX_REPORTED = 5


def check_dataset(dataset_dir: str, parser: str, serialize) -> tuple[int, int, int, list[str]]:
    """(shards, lines, bytes, mismatches) of one dataset directory."""
    files = shard_files(dataset_dir)
    lines = total = 0
    bad = []
    for rel in files:
        with open(os.path.join(dataset_dir, rel), "rb") as fh:
            want = fh.read()
        items = parse_shard(dataset_dir, rel, parser)
        got = serialize(items)
        lines += len(items)
        total += len(want)
        if got != want:
            bad.append(f"{rel}: {first_difference(got, want)}")
    return len(files), lines, total, bad


def main(dirs: list[str]) -> int:
    """Check every dataset directory; print one line per dataset and a summary."""
    parser = "json" if "t" in sys.abiflags else "orjson"
    serialize = serializer_of(parser)
    build = "free-threaded" if "t" in sys.abiflags else "GIL"
    print(f"check-identity: Python {sys.version.split()[0]} ({build}), serializer {parser}, {len(dirs)} datasets")
    failed = 0
    shards_all = lines_all = 0
    for d in dirs:
        t = time.monotonic()
        name = os.path.basename(os.path.normpath(d))
        try:
            shards, lines, total, bad = check_dataset(d, parser, serialize)
        except (OSError, ValueError) as e:
            print(f"  {name}: FAILED: {e}")
            failed += 1
            continue
        if shards == 0:
            print(f"  {name}: FAILED: no shard files")
            failed += 1
            continue
        shards_all += shards
        lines_all += lines
        verdict = "identical" if not bad else f"{len(bad)} shards DIFFER"
        print(f"  {name}: {shards} shards, {lines} lines, {total} bytes: {verdict} ({time.monotonic() - t:.2f} s)")
        for b in bad[:MAX_REPORTED]:
            print(f"    {b}")
        if bad:
            failed += 1
    status = "ok" if not failed else f"{failed} of {len(dirs)} datasets FAILED"
    print(f"check-identity: {shards_all} shards, {lines_all} lines, serializer {parser}: {status}")
    return 0 if not failed else 1
