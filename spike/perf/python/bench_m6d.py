"""M6d (SQLite-only model) and the ``prep-cache`` job (FEAT feat-2-spike-py, REQ-012, ACC-011; spike/perf/README.md 8,
9.3, 9.6, 10, 12.2; spike/perf/sql/README.md; reference: spike/perf/scripts/check_sql.py ``build``).

The M6d file procedure (``build_from_files``) is the build procedure of ``sql/README.md`` with the rows parsed from
the JSONL files of ``data_dir`` in Python (orjson), no object store: connect (``isolation_level=None``),
``pragmas.sql``, ``schema.sql``; the known shard file list (``nodes/`` then ``edges/``, path order), each shard read
and parsed in file order and inserted (``bench_m6.insert_shards``: ``executemany`` per shard slice, ``COMMIT`` and
``BEGIN`` every 100 000 entity rows, the ``shard`` row from ``os.stat`` of the file after its rows); ``indexes.sql``
in one transaction. It is shared by M6d, the M6w setup and ``prep-cache``.

M6d, variants ``sqlite-mem`` (``:memory:``) and ``sqlite-file`` (``<work_dir>/db.sqlite``), cache ``cold`` and
``warm``, all sizes, both widths. Order of one job:

1. SQL files read (untimed); ``sqlite3`` and orjson imported (inside T1, before ``load_phase``).
2. ``gc.disable()`` (GC policy of loads, Design Notes); ``load_phase`` starts right before the connection is opened
   (the first file the job opens); the M6d file procedure; ready signal right after the index transaction
   (``t1`` and the end of ``load_phase`` come from that one clock read).
3. Untimed: ``gc.collect()``, ``gc.freeze()``; ``rss`` = ``VmRSS`` (written in the ``warm`` job only); ``gc.enable()``;
   ``sqlite-file``: ``file_size`` = ``db.sqlite`` plus ``-wal`` and ``-journal`` where present; row counts of
   ``node``, ``edge``, ``shard`` against ``expected/counts.json`` (else ``failed``, exit 3); connection closed.
4. Records: ``t1``, ``load_phase``; ``rss`` (warm); ``file_size`` (``sqlite-file``, both caches).

``prep-cache`` (README 9.6; ``measurement`` = ``prep-cache``, ``run`` 0, ``data_dir`` = the dataset itself): builds
``cache_db`` with the M6d file procedure (leftover ``cache_db``, ``-wal`` and ``-shm`` files of a failed earlier
attempt are removed first), so the ``shard`` table holds ``st_size`` and ``st_mtime_ns`` of the dataset's shard
files; checks the row counts; runs ``PRAGMA wal_checkpoint(TRUNCATE)`` after the last write (it must not report
busy); closes the connection explicitly with ``close()``; exits 0 without ready signal and without records.
"""

import gc
import os
import time

from bench_contract import PREP_CACHE, Bench, CheckFailed, ms, vm_rss_bytes
from bench_m6 import check_rows, connect, create_indexes, file_size, insert_shards, read_sql
from bench_store import parse_shard, shard_files

SQLITE_VARIANTS = ("sqlite-mem", "sqlite-file")
DB_FILE = "db.sqlite"  # README 9.3: temporary SQLite files of M6d and M6w go to <work_dir>/db.sqlite
BUILD_SQL = ("pragmas.sql", "schema.sql", "indexes.sql", "insert_node.sql", "insert_edge.sql", "insert_shard.sql")


def shard_stream(data_dir: str):  # yields (shard path, parsed entities in file order)
    """The shards of ``data_dir`` in file order, each read and parsed with orjson when it is reached."""
    for rel in shard_files(data_dir):
        yield rel, parse_shard(data_dir, rel, "orjson")


def build_from_files(sqlite3, target: str, data_dir: str, sql: dict[str, str], dumps):  # returns the connection
    """The M6d file procedure (module docstring); ``dumps`` is ``orjson.dumps`` (``attrs`` as canonical JSON)."""
    conn = connect(sqlite3, target, sql)
    conn.executescript(sql["schema.sql"])
    insert_shards(conn, shard_stream(data_dir), data_dir, sql, dumps)
    create_indexes(conn, sql)
    return conn


def db_target(bench: Bench) -> tuple[str, str | None]:
    """``(target, db_path)``: ``:memory:`` or a new ``<work_dir>/db.sqlite`` (README 9.3)."""
    job = bench.job
    if job.variant == "sqlite-mem":
        return ":memory:", None
    db_path = os.path.join(job.work_dir, DB_FILE)
    if os.path.exists(db_path):
        raise CheckFailed(f"{job.measurement} needs a new database file, {db_path} exists")
    return db_path, db_path


def prep_cache(bench: Bench) -> int:
    """The preparation job of README 9.6 (no ready signal, no records)."""
    import sqlite3
    import sys

    import orjson

    job = bench.job
    target = job.cache_db
    if job.variant not in SQLITE_VARIANTS or not target:
        print(f"bench: prep-cache needs a SQLite variant and cache_db (got {job.variant}, {target})", file=sys.stderr)
        return 2
    sql = read_sql(job.spike_perf_dir, BUILD_SQL)
    for suffix in ("", "-wal", "-shm", "-journal"):
        try:
            os.unlink(target + suffix)
        except FileNotFoundError:
            pass
    gc.disable()
    t = time.monotonic_ns()
    conn = build_from_files(sqlite3, target, job.data_dir, sql, orjson.dumps)
    try:
        built_ns = time.monotonic_ns() - t
        gc.enable()
        check_rows(conn, job.dataset_dir)
        busy, log_frames, checkpointed = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy:
            raise RuntimeError(f"wal_checkpoint(TRUNCATE) busy ({log_frames} frames, {checkpointed} checkpointed)")
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        conn.close()
    size = os.stat(target).st_size
    wal = target + "-wal"
    wal_size = os.stat(wal).st_size if os.path.exists(wal) else None
    print(
        f"bench: prep-cache {target}: built in {ms(built_ns):.0f} ms, {size} bytes, journal_mode {mode}, "
        f"-wal after close: {'none' if wal_size is None else f'{wal_size} bytes'}",
        file=sys.stderr,
    )
    return 0


def run(bench: Bench) -> int:
    """One M6d job, or the ``prep-cache`` job."""
    if bench.job.measurement == PREP_CACHE:
        return prep_cache(bench)
    import sqlite3

    import orjson

    job = bench.job
    if job.variant not in SQLITE_VARIANTS:
        bench.write(bench.failed(f"M6d is not measured in variant {job.variant} (README 13)"))
        return 3
    target, db_path = db_target(bench)
    sql = read_sql(job.spike_perf_dir, BUILD_SQL)

    gc.disable()
    t_start = time.monotonic_ns()
    conn = build_from_files(sqlite3, target, job.data_dir, sql, orjson.dumps)
    t_ready = bench.ready()

    try:
        gc.collect()
        gc.freeze()
        rss = vm_rss_bytes()
        gc.enable()
        size = file_size(db_path) if db_path else None
        check_rows(conn, job.dataset_dir)
    finally:
        conn.close()

    records = [
        bench.record("t1", bench.t1_ms(), "ms"),
        bench.record("load_phase", ms(t_ready - t_start), "ms"),
    ]
    if job.cache == "warm":
        records.append(bench.record("rss", rss, "bytes"))
    if size is not None:
        records.append(bench.record("file_size", size, "bytes"))
    bench.write(*records)
    return 0
