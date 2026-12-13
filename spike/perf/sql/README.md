# Shared SQL definitions

Used unchanged by both language spikes for every SQLite measurement (M6, M6d, M6w, M6c, M6c-o; FEAT
feat-3-spike-base REQ-013, `spike/perf/README.md` section 8). Each language uses the SQLite of its own binding
(Microsoft.Data.Sqlite, Python `sqlite3`); every M6 result records `select sqlite_version()`. SQLite JSON functions
are not used: the host language parses the JSONL and binds the values.

Files are read as text and executed as they are. Files with several statements (`pragmas.sql`, `schema.sql`,
`indexes.sql`) are executed as a script (Python: `executescript`; C#: one command, which runs all statements);
every other file holds one statement and is prepared once per connection. Parameters use the `:name` style.

## Tables and columns

`schema.sql`: `node(id, shard, type, schema_version, created, updated, name, description, ref, attrs)`,
`edge(id, shard, type, src, dst, directed, schema_version, created, updated, attrs)`, `shard(path, size, mtime_ns)`.

- `shard` (column) is the shard path relative to the dataset directory, e.g. `nodes/0a3.jsonl`.
- `attrs` is the canonical JSON text of the `attrs` object (README section 5), e.g. `{}` or
  `{"by":"rule"}`; `description` and `ref` are `NULL` when the key is absent.
- `schema_version` is an integer, `directed` is `1` for `true`.
- `shard(path, size, mtime_ns)` holds `st_size` and `st_mtime_ns` of every shard file when the database was built or
  last reconciled. C# `FileInfo.LastWriteTimeUtc` has 100 ns resolution; that is enough, because the values are only
  compared within one language (prepared caches are per language, README section 9.6).

So a shard is serialized back canonically from its rows: keys in the order of README section 4.5, `description`
and `ref` left out when `NULL`, `directed` as `true`, `attrs` inserted as the stored text.

## Build procedure

Used by M6 (rows from the loaded object store), M6d and the preparation job of the M6c and M6c-o caches (rows parsed
from the JSONL files of `data_dir`):

1. Open the connection: `:memory:` or the file `<work_dir>/db.sqlite` (a new file). Python: `isolation_level=None`
   (autocommit; transactions are explicit `BEGIN` and `COMMIT` statements).
2. Execute `pragmas.sql` (outside a transaction). File databases use `journal_mode = WAL` and
   `synchronous = NORMAL`; `:memory:` keeps journal mode `memory`.
3. Execute `schema.sql`.
4. Prepare `insert_node.sql`, `insert_edge.sql` and `insert_shard.sql`.
5. `BEGIN`; insert in file order: every `nodes/` shard in path order, then every `edges/` shard in path order; within
   a shard the lines in file order (id order). After the rows of a shard, insert its `shard` row (`st_size`,
   `st_mtime_ns` of the shard file in `data_dir`; M6 takes the stat at build time). After every 100 000 entity rows
   (node and edge rows; `shard` rows do not count) `COMMIT` and `BEGIN` again; `COMMIT` after the last row.
6. `BEGIN`; execute `indexes.sql`; `COMMIT`. The build ends here (M6 `build` and the M6d ready point include the
   index creation).

## Queries (M5 in SQL; M6)

`query_neighbours.sql`, `query_hop2.sql`, `query_hop3.sql`: parameter `:start` (a node id); each returns one row per
distinct visited node id, start excluded, with the M5 definitions of README section 10 (`neighbours`: distance 1
over all edge types, both directions; `hop2`, `hop3`: distance 1 to 2 or 1 to 3 over `from`, `to`, `cc`, ignoring
direction). The visited count is the number of rows; it must equal `expected/visited.jsonl`.

## M6w (SQLite write path)

Per write-list entry: `m6w_update_node.sql` or `m6w_update_edge.sql` (`:updated` = the entry's `new`, `:id`) in
autocommit mode (one implicit transaction per statement); then `select_shard_nodes.sql` or `select_shard_edges.sql`
(`:shard`) returns the rows of that shard in file order, which the host language serializes canonically and writes
by temporary file and rename.

## M6c and M6c-o (reopen a cache)

1. Open `cache_db`, execute `pragmas.sql`, prepare the statements.
2. Stat sweep: `select_shards.sql` gives the recorded `(path, size, mtime_ns)`; a shard file of `data_dir` is
   changed if its `st_size` or `st_mtime_ns` differs from the recorded values.
3. M6c: `BEGIN`; for every changed shard: `delete_shard_nodes.sql` or `delete_shard_edges.sql` (`:shard`), parse the
   file, insert its rows (`insert_node.sql` or `insert_edge.sql`), `update_shard.sql` (`:path`, `:size`,
   `:mtime_ns`); `COMMIT`. Ready when this commit is done.
4. M6c-o: before the stat sweep, `select_all_nodes.sql` and `select_all_edges.sql` read all rows (in id order,
   which is file order, with their `shard`) into the in-memory store; the stat sweep uses `select_shards.sql` as in
   step 2; changed shards are reloaded into the store as in M4b. M6c-o only reads the cache: the reconcile
   statements of step 3 (`delete_shard_*.sql`, `update_shard.sql`) are used by M6c only (README sections 8, 10).

## Check (ACC-011)

Both bindings run the steps above against the s10k datasets and compare with the dataset's expected files:

```
source spike/perf/scripts/spike_env.sh
"$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_sql.py "$GRAPHMGR_SPIKE_DATA"/s10k-r*-c*
spike/perf/dotnet/bin/Release/net10.0/spike-bench check-sql spike/perf/sql "$GRAPHMGR_SPIKE_DATA/tmp" "$GRAPHMGR_SPIKE_DATA"/s10k-r*-c*
```
