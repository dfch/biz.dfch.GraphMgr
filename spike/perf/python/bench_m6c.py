"""M6c (reopen a SQLite cache) and M6c-o (objects from the cache) (FEAT feat-2-spike-py, REQ-013, REQ-015, REQ-009;
spike/perf/README.md 6.4, 8, 9.3, 9.4, 9.5, 9.6, 10, 12.2; spike/perf/sql/README.md "M6c and M6c-o"; reference:
spike/perf/scripts/check_sql.py ``m6c``).

Variant ``sqlite-file`` only (README 13), cache ``cold`` and ``warm`` × ``changes`` 1, 10, 100, all sizes, both
widths. Before T0 the launcher has applied ``writes/m6c-<changes>.jsonl`` to the run copy ``data_dir`` (temporary file
and rename, so those shards get a new mtime) and copied the prepared cache (``prep-cache``, README 9.6) to
``cache_db``. Both measurements run with GC off until ready (GC policy of loads, Design Notes), then ``gc.collect()``,
``gc.freeze()``, ``gc.enable()`` untimed; ``t1`` comes from the ready clock read.

Stat sweep (both, REQ-013, REQ-015): ``select_shards.sql`` gives the recorded ``(path, size, mtime_ns)``; the known
shard file list of ``data_dir`` is listed (``nodes/`` then ``edges/``, name order) and every file is ``os.stat``ed; a
shard is changed if its ``(st_size, st_mtime_ns)`` differs from the recorded values (or it is not recorded).

M6c, phases timed back to back from the start of the job's work:

- ``open``: ``sqlite3.connect(cache_db, isolation_level=None)`` and ``pragmas.sql``;
- ``stat_sweep``: as above;
- ``apply``: ``BEGIN``; per changed shard: ``delete_shard_<kind>s.sql`` (``:shard``), read and parse the file
  (orjson), insert its rows (``insert_<kind>.sql``, one ``executemany`` per shard), ``update_shard.sql`` with
  ``os.stat`` of the file after it is parsed (as ``check_sql.py``); ``COMMIT``. Ready when the commit is done.

M6c-o, phases timed back to back:

- ``read_rows``: connect and ``pragmas.sql`` as M6c, then ``select_all_nodes.sql`` and ``select_all_edges.sql``
  (id order = file order, shard by shard) into the in-memory store of M1 (``bench_store.Store``): one dict per row in
  line key order (``description``/``ref`` left out when NULL, ``directed`` as boolean, ``attrs`` parsed with orjson),
  the consecutive rows of one shard indexed with ``Store.add_shard``;
- ``stat_sweep``: as above (``select_shards.sql`` on the same connection);
- ``apply``: every changed shard reloaded into the store as in M4b (``Store.reload_shard``). Ready after it. M6c-o
  only reads the cache (no reconcile statements); the connection is closed after ready, untimed.

Checks after ready (REQ-009, README 9.4), untimed: ``changed_shards`` equals ``changes`` and the changed shards are
the shards of ``writes/m6c-<changes>.jsonl``; the visited counts of the first 10 ids of ``start/neighbours.txt``
(M6c: ``query_neighbours.sql`` on the reconciled cache; M6c-o: the in-memory ``neighbours`` query of M5) equal
``expected/visited.jsonl``; the entity counts (M6c: rows of ``node``, ``edge``, ``shard``; M6c-o: the store) equal
``expected/counts.json``. A failed check writes one ``failed`` record (metric ``run``) and exits 3.

Records: M6c ``t1``, ``open``, ``stat_sweep``, ``apply``, ``changed_shards``; M6c-o ``t1``, ``read_rows``,
``stat_sweep``, ``apply``, ``changed_shards``.
"""

import gc
import os
import time

from bench_contract import Bench, CheckFailed, ms
from bench_m5 import traversals
from bench_m6 import check_rows, connect, edge_rows, node_rows, read_sql
from bench_store import NODES, Store, check_counts, parse_shard, shard_files

CHECKED_NEIGHBOURS = 10  # README 9.4: the first 10 ids of start/neighbours.txt
M6C_SQL = (
    "pragmas.sql",
    "select_shards.sql",
    "delete_shard_nodes.sql",
    "delete_shard_edges.sql",
    "insert_node.sql",
    "insert_edge.sql",
    "update_shard.sql",
    "query_neighbours.sql",
)
M6CO_SQL = ("pragmas.sql", "select_all_nodes.sql", "select_all_edges.sql", "select_shards.sql")


def stat_sweep(conn, data_dir: str, select_shards: str) -> list[str]:
    """The stat sweep of ``sql/README.md`` step 2 (module docstring): the changed shards in file order."""
    recorded = {path: (size, mtime_ns) for path, size, mtime_ns in conn.execute(select_shards)}
    changed = []
    stat, join = os.stat, os.path.join
    for rel in shard_files(data_dir):
        st = stat(join(data_dir, rel))
        if recorded.get(rel) != (st.st_size, st.st_mtime_ns):
            changed.append(rel)
    return changed


def first_neighbours(dataset_dir: str) -> tuple[list[str], dict]:
    """The first 10 ids of ``start/neighbours.txt`` and ``expected/visited.jsonl`` (README 6.3, 6.6)."""
    from bench_m5 import expected_visited, start_lists

    return start_lists(dataset_dir)["neighbours"][:CHECKED_NEIGHBOURS], expected_visited(dataset_dir)


def check_after_ready(bench: Bench, changed: list[str], neighbours_of) -> None:
    """REQ-009 checks after ready (module docstring), without the entity counts."""
    import json

    job = bench.job
    if len(changed) != job.changes:
        raise CheckFailed(f"changed shards check: {len(changed)} changed shards, expected changes {job.changes}")
    with open(os.path.join(job.dataset_dir, "writes", f"m6c-{job.changes}.jsonl"), "rb") as fh:
        listed = sorted(json.loads(line)["shard"] for line in fh.read().splitlines())
    if sorted(changed) != listed:
        raise CheckFailed(f"changed shards check: detected {sorted(changed)[:5]}..., listed {listed[:5]}...")
    starts, expected = first_neighbours(job.dataset_dir)
    bad = []
    for s in starts:
        got, want = neighbours_of(s), expected.get(("neighbours", s))
        if got != want:
            bad.append(f"neighbours {s}: {got} visited, expected {want}")
    if bad:
        raise CheckFailed(f"visited check ({job.measurement}): {len(bad)} mismatches; first: {bad[0]}")


def run_m6c(bench: Bench, sql: dict[str, str]) -> int:
    """One M6c job."""
    import sqlite3

    import orjson

    job = bench.job
    data_dir, dumps = job.data_dir, orjson.dumps
    clock = time.monotonic_ns

    gc.disable()
    t0 = clock()
    conn = connect(sqlite3, job.cache_db, sql)
    t1 = clock()
    changed = stat_sweep(conn, data_dir, sql["select_shards.sql"])
    t2 = clock()
    conn.execute("BEGIN")
    for rel in changed:
        if rel.startswith(NODES):
            delete, insert, rows_of = sql["delete_shard_nodes.sql"], sql["insert_node.sql"], node_rows
        else:
            delete, insert, rows_of = sql["delete_shard_edges.sql"], sql["insert_edge.sql"], edge_rows
        conn.execute(delete, {"shard": rel})
        items = parse_shard(data_dir, rel, "orjson")
        conn.executemany(insert, rows_of(rel, items, dumps))
        st = os.stat(os.path.join(data_dir, rel))
        conn.execute(sql["update_shard.sql"], {"path": rel, "size": st.st_size, "mtime_ns": st.st_mtime_ns})
    conn.execute("COMMIT")
    t_ready = bench.ready()

    try:
        gc.collect()
        gc.freeze()
        gc.enable()
        text = sql["query_neighbours.sql"]
        check_after_ready(bench, changed, lambda s: len(conn.execute(text, {"start": s}).fetchall()))
        check_rows(conn, job.dataset_dir)
    finally:
        conn.close()

    bench.write(
        bench.record("t1", bench.t1_ms(), "ms"),
        bench.record("open", ms(t1 - t0), "ms"),
        bench.record("stat_sweep", ms(t2 - t1), "ms"),
        bench.record("apply", ms(t_ready - t2), "ms"),
        bench.record("changed_shards", len(changed), "count"),
    )
    return 0


def read_rows(conn, sql: dict[str, str], loads) -> Store:
    """M6c-o ``read_rows`` after the connection is open: all rows into a new store (module docstring)."""
    store = Store()
    add = store.add_shard
    shard, items = None, []
    for i, sh, t, sv, created, updated, name, description, ref, attrs in conn.execute(sql["select_all_nodes.sql"]):
        if sh != shard:
            if items:
                add(shard, items)
            shard, items = sh, []
        d = {"id": i, "type": t, "schema_version": sv, "created": created, "updated": updated, "name": name}
        if description is not None:
            d["description"] = description
        if ref is not None:
            d["ref"] = ref
        d["attrs"] = loads(attrs)
        items.append(d)
    if items:
        add(shard, items)
    shard, items = None, []
    for i, sh, t, src, dst, directed, sv, created, updated, attrs in conn.execute(sql["select_all_edges.sql"]):
        if sh != shard:
            if items:
                add(shard, items)
            shard, items = sh, []
        items.append(
            {
                "id": i,
                "type": t,
                "src": src,
                "dst": dst,
                "directed": bool(directed),
                "schema_version": sv,
                "created": created,
                "updated": updated,
                "attrs": loads(attrs),
            }
        )
    if items:
        add(shard, items)
    return store


def run_m6co(bench: Bench, sql: dict[str, str]) -> int:
    """One M6c-o job."""
    import sqlite3

    import orjson

    job = bench.job
    data_dir = job.data_dir
    clock = time.monotonic_ns

    gc.disable()
    t0 = clock()
    conn = connect(sqlite3, job.cache_db, sql)
    try:
        store = read_rows(conn, sql, orjson.loads)
        t1 = clock()
        changed = stat_sweep(conn, data_dir, sql["select_shards.sql"])
        t2 = clock()
        for rel in changed:
            store.reload_shard(data_dir, rel, "orjson")
        t_ready = bench.ready()
    finally:
        conn.close()

    gc.collect()
    gc.freeze()
    gc.enable()
    neighbours = traversals(store)("neighbours")
    check_after_ready(bench, changed, lambda s: len(neighbours(s)))
    reason = check_counts(store, job.dataset_dir)
    if reason is not None:
        raise CheckFailed(f"{reason} (M6c-o store)")

    bench.write(
        bench.record("t1", bench.t1_ms(), "ms"),
        bench.record("read_rows", ms(t1 - t0), "ms"),
        bench.record("stat_sweep", ms(t2 - t1), "ms"),
        bench.record("apply", ms(t_ready - t2), "ms"),
        bench.record("changed_shards", len(changed), "count"),
    )
    return 0


def run(bench: Bench) -> int:
    """One M6c or M6c-o job."""
    job = bench.job
    if job.variant != "sqlite-file":
        bench.write(bench.failed(f"{job.measurement} is not measured in variant {job.variant} (README 13)"))
        return 3
    if not job.cache_db or not os.path.isfile(job.cache_db) or job.changes is None:
        raise CheckFailed(f"{job.measurement} needs cache_db (README 9.6) and changes: {job.cache_db}, {job.changes}")
    if job.measurement == "M6c":
        return run_m6c(bench, read_sql(job.spike_perf_dir, M6C_SQL))
    return run_m6co(bench, read_sql(job.spike_perf_dir, M6CO_SQL))
