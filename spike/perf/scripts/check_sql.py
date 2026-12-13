"""Check of the shared SQL definitions with Python ``sqlite3`` (FEAT feat-3-spike-base, Task 120.160, ACC-011).

For each dataset directory (meant for s10k), following ``spike/perf/sql/README.md``:

1. builds a ``:memory:`` and a file database with the build procedure (rows parsed from the JSONL files);
2. checks the row counts against ``expected/counts.json``;
3. runs ``query_neighbours.sql``, ``query_hop2.sql`` and ``query_hop3.sql`` for every start id of every start list
   in both databases; the row counts must equal ``expected/visited.jsonl``;
4. reads all rows (``select_all_*.sql``) of the file database and serializes them canonically; the bytes must equal
   the shard files;
5. applies every entry of ``writes/m6w.jsonl`` to the memory database (``m6w_update_*.sql``), reads the shard back
   (``select_shard_*.sql``) and checks the serialized shard against the expected bytes of README section 6.4;
6. reconciles the file database (M6c) with a run copy (hard links) to which ``writes/m6c-10.jsonl`` was applied by
   temporary file and rename: the stat sweep must find exactly 10 changed shards; after the reconcile the changed
   shards read back byte-identical and the first 10 neighbour queries match.

The C# counterpart is ``spike-bench check-sql`` (spike/perf/dotnet/SqlCheck.cs). Run with the pinned CPython:

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_sql.py "$GRAPHMGR_SPIKE_DATA"/s10k-r*-c*

Temporary files go to ``$GRAPHMGR_SPIKE_DATA/tmp``. Exit code 0 if every dataset passes. Standard library only.
"""

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SQL = Path(__file__).resolve().parent.parent / "sql"
BATCH = 100_000
NODE_COLUMNS = ["id", "type", "schema_version", "created", "updated", "name", "description", "ref", "attrs"]
EDGE_COLUMNS = ["id", "type", "src", "dst", "directed", "schema_version", "created", "updated", "attrs"]


def sql(name: str) -> str:
    return (SQL / name).read_text()


def text(value: str) -> str:
    """Canonical JSON string (only '"' and '\\' escaped; the data is printable ASCII)."""
    return json.dumps(value, ensure_ascii=True)


def serialize(kind: str, row: tuple[Any, ...]) -> bytes:
    """One canonical line from a row of select_shard_* (columns in line key order)."""
    parts = []
    for column, value in zip(NODE_COLUMNS if kind == "node" else EDGE_COLUMNS, row, strict=True):
        if value is None:
            continue
        if column == "attrs":
            parts.append(f'"attrs":{value}')
        elif column == "directed":
            parts.append(f'"directed":{"true" if value else "false"}')
        elif column == "schema_version":
            parts.append(f'"schema_version":{value}')
        else:
            parts.append(f'"{column}":{text(value)}')
    return ("{" + ",".join(parts) + "}\n").encode("ascii")


def shard_files(data_dir: Path) -> list[str]:
    """nodes/ shards in path order, then edges/ shards in path order (README section 8 insert order)."""
    return [
        p.relative_to(data_dir).as_posix()
        for kind in ("nodes", "edges")
        for p in sorted((data_dir / kind).glob("*.jsonl"))
    ]


def row(kind: str, shard: str, line: bytes) -> dict[str, Any]:
    """Parameters of insert_node.sql / insert_edge.sql for one JSONL line."""
    e = json.loads(line)
    attrs = json.dumps(e["attrs"], separators=(",", ":"), ensure_ascii=True)
    if kind == "node":
        return {
            "id": e["id"],
            "shard": shard,
            "type": e["type"],
            "schema_version": e["schema_version"],
            "created": e["created"],
            "updated": e["updated"],
            "name": e["name"],
            "description": e.get("description"),
            "ref": e.get("ref"),
            "attrs": attrs,
        }
    return {
        "id": e["id"],
        "shard": shard,
        "type": e["type"],
        "src": e["src"],
        "dst": e["dst"],
        "directed": 1 if e["directed"] else 0,
        "schema_version": e["schema_version"],
        "created": e["created"],
        "updated": e["updated"],
        "attrs": attrs,
    }


def connect(target: str) -> sqlite3.Connection:
    conn = sqlite3.connect(target, isolation_level=None)
    conn.executescript(sql("pragmas.sql"))
    return conn


def build(target: str, data_dir: Path) -> sqlite3.Connection:
    """Build procedure of sql/README.md, rows parsed from the JSONL files (as M6d)."""
    conn = connect(target)
    conn.executescript(sql("schema.sql"))
    insert = {"node": sql("insert_node.sql"), "edge": sql("insert_edge.sql")}
    insert_shard = sql("insert_shard.sql")
    conn.execute("BEGIN")
    rows = 0
    for shard in shard_files(data_dir):
        kind = "node" if shard.startswith("nodes/") else "edge"
        path = data_dir / shard
        for line in path.read_bytes().splitlines():
            conn.execute(insert[kind], row(kind, shard, line))
            rows += 1
            if rows % BATCH == 0:
                conn.execute("COMMIT")
                conn.execute("BEGIN")
        st = os.stat(path)
        conn.execute(insert_shard, {"path": shard, "size": st.st_size, "mtime_ns": st.st_mtime_ns})
    conn.execute("COMMIT")
    # One transaction for all indexes; inside the script, because executescript() commits a pending transaction.
    conn.executescript("BEGIN;\n" + sql("indexes.sql") + "COMMIT;\n")
    return conn


class Check:
    def __init__(self, dataset: Path) -> None:
        self.dataset = dataset
        self.errors: list[str] = []
        self.visited = [json.loads(line) for line in (dataset / "expected/visited.jsonl").read_bytes().splitlines()]

    def fail(self, message: str) -> None:
        self.errors.append(message)
        if len(self.errors) <= 20:
            print(f"  FAIL {message}")

    def queries(self, conn: sqlite3.Connection, label: str, expected: list[dict[str, Any]]) -> None:
        text_of = {q: sql(f"query_{q}.sql") for q in ("neighbours", "hop2", "hop3")}
        for v in expected:
            count = len(conn.execute(text_of[v["query"]], {"start": v["start_id"]}).fetchall())
            if count != v["visited"]:
                self.fail(f"{label}: {v['query']} {v['start_id']}: {count} rows, expected {v['visited']}")

    def counts(self, conn: sqlite3.Connection, label: str) -> None:
        counts = json.loads((self.dataset / "expected/counts.json").read_bytes())
        actual = tuple(conn.execute(f"select count(*) from {t}").fetchone()[0] for t in ("node", "edge", "shard"))
        expected = (counts["nodes"], counts["edges"], counts["node_shards"] + counts["edge_shards"])
        if actual != expected:
            self.fail(f"{label}: row counts {actual}, expected {expected}")

    def select_all(self, conn: sqlite3.Connection) -> None:
        for kind, table in (("node", "nodes"), ("edge", "edges")):
            expected = b"".join(
                (self.dataset / s).read_bytes() for s in shard_files(self.dataset) if s.startswith(table + "/")
            )
            rows = conn.execute(sql(f"select_all_{table}.sql")).fetchall()
            # select_all_* has the shard as second column; serialize without it.
            actual = b"".join(serialize(kind, r[:1] + r[2:]) for r in rows)
            if actual != expected:
                self.fail(f"select_all_{table}.sql: serialized rows differ from the shard files")

    def m6w(self, conn: sqlite3.Connection) -> None:
        shards: dict[str, bytes] = {}
        entries = [json.loads(line) for line in (self.dataset / "writes/m6w.jsonl").read_bytes().splitlines()]
        for e in entries:
            table = "nodes" if e["kind"] == "node" else "edges"
            conn.execute(sql(f"m6w_update_{e['kind']}.sql"), {"updated": e["new"], "id": e["id"]})
            old = shards.get(e["shard"], (self.dataset / e["shard"]).read_bytes())
            needle = f'"id":"{e["id"]}",'.encode()
            start = old.index(needle)
            end = old.index(b"\n", start)
            line = old[start:end].replace(f'"updated":"{e["old"]}"'.encode(), f'"updated":"{e["new"]}"'.encode())
            shards[e["shard"]] = old[:start] + line + old[end:]
            rows = conn.execute(sql(f"select_shard_{table}.sql"), {"shard": e["shard"]}).fetchall()
            if b"".join(serialize(e["kind"], r) for r in rows) != shards[e["shard"]]:
                self.fail(f"m6w: seq {e['seq']}: shard {e['shard']} read back differs from the expected bytes")
        print(f"  m6w: {len(entries)} updates read back byte-identical" if not self.errors else "  m6w: failed")

    def m6c(self, db_path: Path, work: Path) -> None:
        """Reconcile a cache built from the dataset with a hard-linked run copy changed by m6c-10."""
        data = work / "data"
        for kind in ("nodes", "edges"):
            (data / kind).mkdir(parents=True)
            for p in (self.dataset / kind).glob("*.jsonl"):
                os.link(p, data / kind / p.name)
        entries = [json.loads(line) for line in (self.dataset / "writes/m6c-10.jsonl").read_bytes().splitlines()]
        for e in entries:
            path = data / e["shard"]
            content = path.read_bytes()
            new = content.replace(f'"updated":"{e["old"]}"'.encode(), f'"updated":"{e["new"]}"'.encode(), 1)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(new)
            os.rename(tmp, path)
        conn = connect(str(db_path))
        recorded = {p: (s, m) for p, s, m in conn.execute(sql("select_shards.sql"))}
        changed = []
        for shard in shard_files(data):
            st = os.stat(data / shard)
            if recorded.get(shard) != (st.st_size, st.st_mtime_ns):
                changed.append(shard)
        if sorted(changed) != sorted(e["shard"] for e in entries):
            self.fail(f"m6c: stat sweep found {len(changed)} changed shards: {changed}")
        conn.execute("BEGIN")
        for shard in changed:
            kind, table = ("node", "nodes") if shard.startswith("nodes/") else ("edge", "edges")
            conn.execute(sql(f"delete_shard_{table}.sql"), {"shard": shard})
            for line in (data / shard).read_bytes().splitlines():
                conn.execute(sql(f"insert_{kind}.sql"), row(kind, shard, line))
            st = os.stat(data / shard)
            conn.execute(sql("update_shard.sql"), {"path": shard, "size": st.st_size, "mtime_ns": st.st_mtime_ns})
        conn.execute("COMMIT")
        for shard in changed:
            kind, table = ("node", "nodes") if shard.startswith("nodes/") else ("edge", "edges")
            rows = conn.execute(sql(f"select_shard_{table}.sql"), {"shard": shard}).fetchall()
            if b"".join(serialize(kind, r) for r in rows) != (data / shard).read_bytes():
                self.fail(f"m6c: shard {shard} differs from the changed file after the reconcile")
        recorded = {p: (s, m) for p, s, m in conn.execute(sql("select_shards.sql"))}
        again = [
            s for s in shard_files(data) if recorded[s] != (os.stat(data / s).st_size, os.stat(data / s).st_mtime_ns)
        ]
        if again:
            self.fail(f"m6c: {len(again)} shards still differ after the reconcile")
        self.counts(conn, "m6c")
        self.queries(conn, "m6c", [v for v in self.visited if v["query"] == "neighbours"][:10])
        conn.close()
        print(f"  m6c: {len(changed)} changed shards detected and reconciled")

    def run(self) -> bool:
        began = time.monotonic()
        print(f"{self.dataset.name}: sqlite {sqlite3.sqlite_version}")
        tmp_root = Path(os.environ.get("GRAPHMGR_SPIKE_DATA", tempfile.gettempdir())) / "tmp"
        tmp_root.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="check-sql-", dir=tmp_root))
        try:
            mem = build(":memory:", self.dataset)
            db_path = work / "db.sqlite"
            file_db = build(str(db_path), self.dataset)
            mode = (
                file_db.execute("pragma journal_mode").fetchone()[0],
                mem.execute("pragma journal_mode").fetchone()[0],
            )
            print(f"  built :memory: and file database (journal_mode file {mode[0]}, memory {mode[1]})")
            for conn, label in ((mem, "memory"), (file_db, "file")):
                self.counts(conn, label)
                self.queries(conn, label, self.visited)
            print(f"  queries: {len(self.visited)} visited counts checked in both databases")
            self.select_all(file_db)
            file_db.close()
            self.m6w(mem)
            mem.close()
            self.m6c(db_path, work)
        finally:
            shutil.rmtree(work)
        print(f"  {'ok' if not self.errors else f'{len(self.errors)} errors'} ({time.monotonic() - began:.1f} s)")
        return not self.errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("datasets", nargs="+", type=Path, help="dataset directories (s10k)")
    args = parser.parse_args()
    results = [Check(d).run() for d in args.datasets]
    print(f"{sum(results)} of {len(results)} datasets pass")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
