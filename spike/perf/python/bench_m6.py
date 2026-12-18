"""M6 (SQLite built from the loaded object store) (FEAT feat-2-spike-py, REQ-008, REQ-009; spike/perf/README.md 8,
10, 12.2; spike/perf/sql/README.md; reference: spike/perf/scripts/check_sql.py).

Variants (README 13): ``sqlite-mem`` (``:memory:``) and ``sqlite-file`` (``<work_dir>/db.sqlite``), on CPython 3.14
(GIL) with ``sqlite3`` and orjson, width 3 only; the setup load is the ``cpython-st`` procedure
(``bench_store.setup_load``). The shared SQL files of ``<spike_perf_dir>/sql/`` are used unchanged.

Order of one job:

1. SQL files, start lists and ``expected/visited.jsonl`` are read (untimed); ``sqlite3`` is imported.
2. Setup load of ``data_dir`` (untimed; GC off during the load, then ``gc.collect()``, ``gc.freeze()``,
   ``gc.enable()``), entity-count check.
3. Ready signal (after the setup load, before the measured operations; no ``t1``, README 12.2).
4. ``gc.collect()`` (full collection), ``VmRSS`` before the build.
5. ``build``, timed (GC on) from opening the connection to the end of index creation, with the build procedure of
   ``sql/README.md`` (as ``check_sql.build``, but the rows come from the store): connect (``isolation_level=None``),
   ``pragmas.sql``, ``schema.sql``; ``BEGIN``; per shard in file order (``nodes/`` then ``edges/``, path order; the
   store keeps that order) its rows in file order through ``insert_node.sql`` / ``insert_edge.sql``, then its
   ``shard`` row (``os.stat`` of the shard file in ``data_dir`` at build time) through ``insert_shard.sql``; ``COMMIT``
   and ``BEGIN`` after every 100 000 entity rows; ``COMMIT``; ``indexes.sql`` in one transaction (inside the
   script, because ``executescript`` commits a pending transaction). Row values (``sql/README.md``): ``attrs`` as
   canonical JSON text (orjson, the key order of the parsed dict), ``description`` and ``ref`` NULL when absent,
   ``directed`` 1 or 0. The rows of a shard go through ``executemany`` of the same statement (one prepared
   statement, one step per row), split at the 100 000-row commit points.
6. ``gc.collect()``, ``VmRSS`` after the build: ``rss_delta`` = after minus before. ``sqlite-file``: ``file_size`` =
   size of ``db.sqlite`` plus ``db.sqlite-wal`` and ``db.sqlite-journal`` where present.
7. Row counts against ``expected/counts.json`` (untimed); then the M5 protocol in SQL (``bench_m5.run_queries``):
   per query one untimed pass, then one timed pass over the start list; one operation is the execution of
   ``query_<query>.sql`` with ``:start`` and ``fetchall()``; visited = number of rows.
8. Check (REQ-009): every visited count of the timed pass equals ``expected/visited.jsonl`` (else ``failed``,
   metric ``run``, exit 3); the connection is closed explicitly.
9. Records: ``build``, ``rss_delta``, ``file_size`` (file only), and per ``query`` ``query_*`` and ``visited_sum``;
   ``params.sqlite_version`` = ``select sqlite_version()`` on every record.
"""

import gc
import os
import time
from itertools import islice

from bench_contract import Bench, CheckFailed, ms, vm_rss_bytes
from bench_m5 import QUERIES, check_visited, expected_visited, query_records, run_queries, start_lists
from bench_store import NODES, setup_load

M6_VARIANTS = ("sqlite-mem", "sqlite-file")
BATCH = 100_000  # sql/README.md build step 5: COMMIT and BEGIN after every 100 000 entity rows
DB_FILE = "db.sqlite"  # README 9.3: temporary SQLite files of M6 go to <work_dir>/db.sqlite
SQL_FILES = (
    "pragmas.sql",
    "schema.sql",
    "indexes.sql",
    "insert_node.sql",
    "insert_edge.sql",
    "insert_shard.sql",
    *(f"query_{q}.sql" for q in QUERIES),
)


def read_sql(spike_perf_dir: str, names: tuple[str, ...] = SQL_FILES) -> dict[str, str]:
    """The shared SQL files (default: those of M6), read as text (``sql/README.md``: executed as they are)."""
    texts = {}
    for name in names:
        with open(os.path.join(spike_perf_dir, "sql", name), encoding="utf-8") as fh:
            texts[name] = fh.read()
    return texts


def node_rows(shard: str, items: list, dumps):  # yields the parameters of insert_node.sql
    """Parameters of ``insert_node.sql`` for the nodes of one shard, in file order."""
    for e in items:
        yield {
            "id": e["id"],
            "shard": shard,
            "type": e["type"],
            "schema_version": e["schema_version"],
            "created": e["created"],
            "updated": e["updated"],
            "name": e["name"],
            "description": e.get("description"),
            "ref": e.get("ref"),
            "attrs": dumps(e["attrs"]).decode("ascii"),
        }


def edge_rows(shard: str, items: list, dumps):  # yields the parameters of insert_edge.sql
    """Parameters of ``insert_edge.sql`` for the edges of one shard, in file order."""
    for e in items:
        yield {
            "id": e["id"],
            "shard": shard,
            "type": e["type"],
            "src": e["src"],
            "dst": e["dst"],
            "directed": 1 if e["directed"] else 0,
            "schema_version": e["schema_version"],
            "created": e["created"],
            "updated": e["updated"],
            "attrs": dumps(e["attrs"]).decode("ascii"),
        }


def connect(sqlite3, target: str, sql: dict[str, str]):  # returns the open connection
    """``sql/README.md`` build steps 1 and 2 (also the first step of M6c and M6c-o): open the connection with
    ``isolation_level=None`` (explicit transactions) and execute ``pragmas.sql``."""
    conn = sqlite3.connect(target, isolation_level=None)
    conn.executescript(sql["pragmas.sql"])
    return conn


def insert_shards(conn, shards, data_dir: str, sql: dict[str, str], dumps) -> None:
    """``sql/README.md`` build step 5: ``shards`` yields ``(shard path, entities in file order)`` in file order
    (``nodes/`` then ``edges/``, path order); per shard its rows, then its ``shard`` row (``os.stat`` of the file in
    ``data_dir``, taken when the shard is inserted); ``COMMIT`` and ``BEGIN`` after every 100 000 entity rows.

    The rows of a shard go through ``executemany`` of the same statement (one prepared statement, one step per
    row), one call per slice of the shard between two commit points (owner decision of 2026-12-13).
    """
    insert_node, insert_edge, insert_shard = sql["insert_node.sql"], sql["insert_edge.sql"], sql["insert_shard.sql"]
    conn.execute("BEGIN")
    pending = 0  # entity rows since the last COMMIT
    for shard, items in shards:
        if shard.startswith(NODES):
            statement, rows = insert_node, node_rows(shard, items, dumps)
        else:
            statement, rows = insert_edge, edge_rows(shard, items, dumps)
        left = len(items)
        while left:
            take = min(left, BATCH - pending)
            conn.executemany(statement, islice(rows, take))
            left -= take
            pending += take
            if pending == BATCH:
                conn.execute("COMMIT")
                conn.execute("BEGIN")
                pending = 0
        st = os.stat(os.path.join(data_dir, shard))
        conn.execute(insert_shard, {"path": shard, "size": st.st_size, "mtime_ns": st.st_mtime_ns})
    conn.execute("COMMIT")


def create_indexes(conn, sql: dict[str, str]) -> None:
    """``sql/README.md`` build step 6: ``indexes.sql`` in one transaction (inside the script, because
    ``executescript()`` commits a pending transaction)."""
    conn.executescript("BEGIN;\n" + sql["indexes.sql"] + "COMMIT;\n")


def build(sqlite3, target: str, store, data_dir: str, sql: dict[str, str], dumps):  # returns the open connection
    """The build procedure of ``sql/README.md`` from the store (README 10, M6); see the module docstring, step 5.
    ``dumps`` is ``orjson.dumps`` (``attrs`` as canonical JSON text)."""
    conn = connect(sqlite3, target, sql)
    conn.executescript(sql["schema.sql"])
    insert_shards(conn, store.shards.items(), data_dir, sql, dumps)
    create_indexes(conn, sql)
    return conn


def check_rows(conn, dataset_dir: str) -> None:
    """Row counts of ``node``, ``edge`` and ``shard`` against ``expected/counts.json`` (untimed, as check_sql)."""
    import json

    with open(os.path.join(dataset_dir, "expected", "counts.json"), "rb") as fh:
        counts = json.loads(fh.read())
    actual = tuple(conn.execute(f"select count(*) from {t}").fetchone()[0] for t in ("node", "edge", "shard"))
    expected = (counts["nodes"], counts["edges"], counts["node_shards"] + counts["edge_shards"])
    if actual != expected:
        raise CheckFailed(f"row count check: (node, edge, shard) rows {actual}, expected {expected}")


def file_size(db_path: str) -> int:
    """README 12.2: database file plus ``-wal`` and ``-journal`` files (where present)."""
    total = 0
    for suffix in ("", "-wal", "-journal"):
        try:
            total += os.stat(db_path + suffix).st_size
        except FileNotFoundError:
            if not suffix:
                raise
    return total


def run(bench: Bench) -> int:
    """One M6 job."""
    import sqlite3

    import orjson

    job = bench.job
    if job.variant not in M6_VARIANTS:
        bench.write(bench.failed(f"M6 is not measured in variant {job.variant} (README 13)"))
        return 3
    in_file = job.variant == "sqlite-file"
    db_path = os.path.join(job.work_dir, DB_FILE)
    if in_file and os.path.exists(db_path):
        raise CheckFailed(f"M6 needs a new database file, {db_path} exists")
    target = db_path if in_file else ":memory:"
    sql = read_sql(job.spike_perf_dir)
    lists = start_lists(job.dataset_dir)
    expected = expected_visited(job.dataset_dir)

    store = setup_load(job.data_dir, bench)
    bench.ready()

    gc.collect()
    rss_before = vm_rss_bytes()
    t = time.monotonic_ns()
    conn = build(sqlite3, target, store, job.data_dir, sql, orjson.dumps)
    build_ns = time.monotonic_ns() - t
    gc.collect()
    rss_after = vm_rss_bytes()
    size = file_size(db_path) if in_file else None

    try:
        check_rows(conn, job.dataset_dir)
        texts = {q: sql[f"query_{q}.sql"] for q in QUERIES}

        def query_of(q: str):  # returns a function: start id -> rows
            text, execute = texts[q], conn.execute
            return lambda start: execute(text, {"start": start}).fetchall()

        results = run_queries(lists, query_of)
    finally:
        conn.close()
    check_visited(lists, results, expected, f"M6 {job.variant}")

    records = [
        bench.record("build", ms(build_ns), "ms"),
        bench.record("rss_delta", rss_after - rss_before, "bytes"),
    ]
    if in_file:
        records.append(bench.record("file_size", size, "bytes"))
    records += query_records(bench, results)
    bench.write(*records)
    return 0
