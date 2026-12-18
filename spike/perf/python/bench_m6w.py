"""M6w (SQLite write path) (FEAT feat-2-spike-py, REQ-012, REQ-009; spike/perf/README.md 6.4, 8, 9.4, 9.5, 10, 12.2;
spike/perf/sql/README.md "M6w"; reference: spike/perf/scripts/check_sql.py ``m6w``).

Variants (README 13): ``sqlite-mem`` (``:memory:``) and ``sqlite-file`` (``<work_dir>/db.sqlite``), all sizes, both
widths, in-process series ``kind``. ``data_dir`` is the run copy of the launcher (hard links, README 9.5); shards are
replaced only by temporary file and rename.

Order of one job:

1. SQL files and ``writes/m6w.jsonl`` read (untimed).
2. Setup as M6d, untimed: ``gc.disable()``, the M6d file procedure from ``data_dir`` (``bench_m6d.build_from_files``),
   ``gc.collect()``, ``gc.freeze()``, ``gc.enable()``; row counts against ``expected/counts.json``.
3. Ready signal (after the setup, before the measured operations; no ``t1``, README 12.2).
4. Per entry (GC on): untimed, the ``old`` check: the entity's line in the run copy's shard file carries
   ``"updated":"<old>"`` (README 6.4; owner decision of 2026-12-14: no SQL outside ``sql/``, so ``row_update`` is not
   pre-warmed by a check query), and for the first 10
   entries the expected bytes (README 6.4, 9.4: after all earlier writes of the job to that shard, the first write
   starting from the original bytes in ``dataset_dir``). Timed, each step on its own, back to back:
   ``row_update``: ``m6w_update_<kind>.sql`` (``:updated`` = ``new``, ``:id``) in autocommit mode;
   ``shard_read``: ``select_shard_<kind>s.sql`` (``:shard``) with ``fetchall()``;
   ``shard_write``: serialize the rows canonically (orjson; one dict per row in line key order, ``description`` and
   ``ref`` left out when NULL, ``directed`` as boolean, ``attrs`` inserted as the stored text via
   ``orjson.Fragment``), write ``<shard>.tmp`` and rename it over the shard, without fsync;
   ``total``: from before the update to after the rename. Untimed after it: for the first 10 entries the written file
   must equal the expected bytes (else ``failed``, exit 3).
5. Connection closed; records per ``kind`` (``node``, ``edge``): ``row_update_*``, ``shard_read_*``,
   ``shard_write_*``, ``total_*`` (p50, p95, p99, count).
"""

import gc
import os
import time

from bench_contract import Bench, CheckFailed
from bench_m3 import expected_after, first_difference, read_list
from bench_m6 import check_rows, read_sql
from bench_m6d import BUILD_SQL, SQLITE_VARIANTS, build_from_files, db_target

KINDS = ("node", "edge")
CHECKED_WRITES = 10  # README 9.4: the first 10 shards written are checked against the expected bytes
M6W_SQL = (
    *BUILD_SQL,
    "m6w_update_node.sql",
    "m6w_update_edge.sql",
    "select_shard_nodes.sql",
    "select_shard_edges.sql",
)
UPDATED_AT = len('"updated":"')  # the value follows this key in a line (README 4.5)


def check_old(data_dir: str, entry: dict) -> None:
    """README 6.4 ``old`` check of M6w (owner decision of 2026-12-14): the entity's line in the run copy's shard
    file carries ``"updated":"<old>"``. Untimed, before the timed steps; it reads only the file (the shard file of
    the run copy mirrors the rows, every write of the job rewrites both), so no SQLite page is touched."""
    with open(os.path.join(data_dir, entry["shard"]), "rb") as fh:
        data = fh.read()
    key = f'{{"id":"{entry["id"]}",'.encode()
    start = 0 if data.startswith(key) else data.find(b"\n" + key) + 1
    if start == 0 and not data.startswith(key):
        raise CheckFailed(f"old check: m6w seq {entry['seq']}: id {entry['id']} has no line in {entry['shard']}")
    line = data[start : data.index(b"\n", start)]
    at = line.find(b'"updated":"')
    got = line[at + UPDATED_AT : at + UPDATED_AT + 24].decode("ascii") if at >= 0 else None
    if got != entry["old"]:
        raise CheckFailed(f"old check: m6w seq {entry['seq']}: updated {got} != old {entry['old']}")


def row_serializer(orjson):  # returns kind -> function(rows) -> shard bytes
    """Canonical shard bytes from the rows of ``select_shard_*.sql`` (columns in line key order, README 4.5, 5;
    ``sql/README.md`` "Tables and columns"), as ``check_sql.serialize`` but with orjson."""
    dumps, opt, fragment = orjson.dumps, orjson.OPT_APPEND_NEWLINE, orjson.Fragment

    def nodes(rows: list) -> bytes:
        out = []
        for i, t, sv, created, updated, name, description, ref, attrs in rows:
            d = {"id": i, "type": t, "schema_version": sv, "created": created, "updated": updated, "name": name}
            if description is not None:
                d["description"] = description
            if ref is not None:
                d["ref"] = ref
            d["attrs"] = fragment(attrs)
            out.append(dumps(d, option=opt))
        return b"".join(out)

    def edges(rows: list) -> bytes:
        return b"".join(
            [
                dumps(
                    {
                        "id": i,
                        "type": t,
                        "src": src,
                        "dst": dst,
                        "directed": bool(directed),
                        "schema_version": sv,
                        "created": created,
                        "updated": updated,
                        "attrs": fragment(attrs),
                    },
                    option=opt,
                )
                for i, t, src, dst, directed, sv, created, updated, attrs in rows
            ]
        )

    return {"node": nodes, "edge": edges}


def run(bench: Bench) -> int:
    """One M6w job."""
    import sqlite3

    import orjson

    job = bench.job
    if job.variant not in SQLITE_VARIANTS:
        bench.write(bench.failed(f"M6w is not measured in variant {job.variant} (README 13)"))
        return 3
    target, _ = db_target(bench)
    sql = read_sql(job.spike_perf_dir, M6W_SQL)
    entries = read_list(job.dataset_dir, "m6w.jsonl")
    serialize = row_serializer(orjson)
    data_dir = job.data_dir

    gc.disable()
    conn = build_from_files(sqlite3, target, data_dir, sql, orjson.dumps)
    try:
        gc.collect()
        gc.freeze()
        gc.enable()
        check_rows(conn, job.dataset_dir)
        bench.ready()

        update = {k: sql[f"m6w_update_{k}.sql"] for k in KINDS}
        select = {k: sql[f"select_shard_{k}s.sql"] for k in KINDS}
        execute = conn.execute
        clock = time.monotonic_ns
        steps = {k: {"row_update": [], "shard_read": [], "shard_write": [], "total": []} for k in KINDS}
        expected: dict[str, bytes] = {}  # shard -> bytes after the job's earlier checked writes to it
        for n, entry in enumerate(entries):
            kind, rel = entry["kind"], entry["shard"]
            check_old(data_dir, entry)
            checked = n < CHECKED_WRITES
            if checked:
                before = expected.get(rel)
                if before is None:
                    with open(os.path.join(job.dataset_dir, rel), "rb") as fh:
                        before = fh.read()
                expected[rel] = expected_after(before, entry)
            path = os.path.join(data_dir, rel)
            tmp = path + ".tmp"
            params_update = {"updated": entry["new"], "id": entry["id"]}
            params_select = {"shard": rel}
            to_bytes, update_sql, select_sql = serialize[kind], update[kind], select[kind]

            t0 = clock()
            execute(update_sql, params_update)
            t1 = clock()
            rows = execute(select_sql, params_select).fetchall()
            t2 = clock()
            data = to_bytes(rows)
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.rename(tmp, path)
            t3 = clock()

            s = steps[kind]
            s["row_update"].append(t1 - t0)
            s["shard_read"].append(t2 - t1)
            s["shard_write"].append(t3 - t2)
            s["total"].append(t3 - t0)
            if checked:
                with open(path, "rb") as fh:
                    written = fh.read()
                if written != expected[rel]:
                    raise CheckFailed(
                        f"write check: m6w seq {entry['seq']}: {rel} differs from the expected bytes of README 6.4 "
                        f"({first_difference(written, expected[rel])})"
                    )
    finally:
        conn.close()

    records = []
    for kind in KINDS:
        for quantity, durations in steps[kind].items():
            records += bench.latency(quantity, durations, kind=kind)
    bench.write(*records)
    return 0
