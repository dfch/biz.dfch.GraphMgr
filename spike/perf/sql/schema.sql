-- Shared SQL (spike/perf/README.md section 8): tables only; indexes are created after the bulk insert (indexes.sql).
-- attrs holds the canonical JSON text of the entity's attrs object; description and ref are NULL when absent;
-- shard is the shard path relative to the dataset directory, e.g. 'nodes/0a3.jsonl'; directed is 1 for true.
CREATE TABLE node (
    id TEXT NOT NULL,
    shard TEXT NOT NULL,
    type TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT,
    ref TEXT,
    attrs TEXT NOT NULL
);
CREATE TABLE edge (
    id TEXT NOT NULL,
    shard TEXT NOT NULL,
    type TEXT NOT NULL,
    src TEXT NOT NULL,
    dst TEXT NOT NULL,
    directed INTEGER NOT NULL,
    schema_version INTEGER NOT NULL,
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    attrs TEXT NOT NULL
);
-- Stat of every shard file when the database was built or last reconciled (M6c, M6c-o).
CREATE TABLE shard (
    path TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL
);
