// M6d (SQLite-only model), M6w (SQLite write path), M6c (reopen a SQLite cache), M6c-o (objects from a SQLite cache)
// and the prep-cache job of the C# spike (FEAT feat-1-spike-cs REQ-009, REQ-012 to REQ-014, Tasks 145.110 to
// 145.130; spike/perf/README.md sections 6.4, 8, 9.3 to 9.6, 10, 12.2, 13; spike/perf/sql/README.md), on the
// reusable layer of Sqlite.cs. scripts/check_sql.py and spike-bench check-sql are the reference for the build
// procedure, the M6w read-back and the M6c reconcile.
using System.Diagnostics;
using Microsoft.Data.Sqlite;

internal static class SqliteModelMeasurements
{
    /// <summary>The ids of <c>start/neighbours.txt</c> checked after ready by M6c and M6c-o (README 9.4).</summary>
    private const int NeighbourChecks = 10;

    /// <summary>M6d in <c>sqlite-mem</c> and <c>sqlite-file</c>, cache <c>cold</c> or <c>warm</c> (README 10): the
    /// build procedure with the JSONL files of <c>data_dir</c> parsed in C# (<see cref="FileBuilder"/>), no object
    /// store; ready after the index creation. Records <c>t1</c>, <c>load_phase</c> (first file opened to ready),
    /// <c>rss</c> (warm: <c>VmRSS</c> after ready, read after a full GC as M2), <c>file_size</c> (file).</summary>
    public static void M6d(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Lib != "none" || job.Series.Cache is not ("cold" or "warm") || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M6d runs with lib none and cache cold or warm, got {job.Lib}/{job.Series}");
        }
        string target = NewTarget(job);
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));

        SqliteDb db = FileBuilder.Build(job.DataDir, job.ShardChars, target, sql, out long firstOpenNs);
        ReadyPoint ready = ctx.SignalReady();
        using (db)
        {
            // Memory and size first, before the count queries can grow the page cache.
            long? rss = job.Series.Cache == "warm" ? RssAfterFullGc() : null;
            long? fileSize = target != SqliteDb.Memory ? SqliteDb.FileSize(target) : null;
            ctx.Records.SqliteVersion = db.Version();
            SqlCountCheck.Run(db, job.DatasetDir);

            RecordWriter records = ctx.Records;
            records.Ms("t1", ready.T1Ms);
            records.Ms("load_phase", Clock.Ms(firstOpenNs, ready.TReadyNs));
            if (rss is long r)
            {
                records.Bytes("rss", r);
            }
            if (fileSize is long size)
            {
                records.Bytes("file_size", size);
            }
        }
    }

    /// <summary>M6w in <c>sqlite-mem</c> and <c>sqlite-file</c> (README 10): setup as M6d from the run copy
    /// (untimed), ready; then for each entry of <c>m6w.jsonl</c>: the <c>old</c> check against the row (untimed),
    /// <c>m6w_update_*.sql</c> in autocommit (<c>row_update</c>), <c>select_shard_*.sql</c> read into entities
    /// (<c>shard_read</c>), canonical serialization and the write of the shard to the run copy by temporary file and
    /// rename without fsync (<c>shard_write</c>); <c>total</c> from before the update to after the rename. The first
    /// 10 shards written are checked against the expected bytes (README 6.4, 9.4). Records per <c>kind</c>.</summary>
    public static void M6w(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Lib != "none" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M6w runs with lib none and without a process-level series, got " +
                                           $"{job.Lib}/{job.Series}");
        }
        string target = NewTarget(job);
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));
        List<WriteEntry> entries = WriteEntry.ReadList(job.DatasetDir, "m6w");

        using SqliteDb db = FileBuilder.Build(job.DataDir, job.ShardChars, target, sql, out _);
        ctx.SignalReady();
        SqlCountCheck.Run(db, job.DatasetDir);
        ctx.Records.SqliteVersion = db.Version();

        var steps = new Dictionary<EntityKind, List<double>[]>
        {
            [EntityKind.Node] = [[], [], [], []],
            [EntityKind.Edge] = [[], [], [], []],
        };
        var check = new WriteCheck(job.DatasetDir, job.DataDir, "m6w");
        using (var paths = new M6wStatements(db))
        using (var writer = new ShardWriter(null, job.DataDir, job.DatasetDir, fsync: false))
        using (var serializer = new CanonicalSerializer())
        {
            foreach (WriteEntry entry in entries)
            {
                paths.CheckOld(entry);
                var (update, select, reader) = paths.Of(entry.Kind);
                update.Parameters[":updated"].Value = entry.NewText;
                update.Parameters[":id"].Value = entry.IdText;
                select.Parameters[":shard"].Value = entry.Shard;

                long t0 = Stopwatch.GetTimestamp();
                int changed = update.ExecuteNonQuery();
                long t1 = Stopwatch.GetTimestamp();
                var rows = new List<Entity>();
                using (SqliteDataReader r = select.ExecuteReader())
                {
                    while (r.Read())
                    {
                        rows.Add(reader.Read(r));
                    }
                }
                var shard = new Shard(entry.Kind, ShardPrefix(entry.Kind, entry.Shard)) { Entities = [.. rows] };
                long t2 = Stopwatch.GetTimestamp();
                writer.WriteTemp(entry.Shard, serializer.Serialize(shard));
                writer.Replace(entry.Shard);
                long t3 = Stopwatch.GetTimestamp();

                if (changed != 1)
                {
                    throw new CheckFailedException($"m6w seq {entry.Seq}: update changed {changed} rows");
                }
                List<double>[] s = steps[entry.Kind];
                s[0].Add(Clock.Ms(t0, t1));
                s[1].Add(Clock.Ms(t1, t2));
                s[2].Add(Clock.Ms(t2, t3));
                s[3].Add(Clock.Ms(t0, t3));
                check.AfterWrite(entry);
            }
        }
        Console.Error.WriteLine($"M6w write check m6w: first {check.Shards} shards written, {check.Writes} writes " +
                                $"equal the expected bytes; {entries.Count} old checks passed");
        foreach (var (kind, name) in new[] { (EntityKind.Node, "node"), (EntityKind.Edge, "edge") })
        {
            var series = new InProcessSeries(Kind: name);
            string[] quantities = ["row_update", "shard_read", "shard_write", "total"];
            for (int i = 0; i < quantities.Length; i++)
            {
                ctx.Records.Latency(quantities[i], steps[kind][i], series);
            }
        }
    }

    /// <summary>The prep-cache job (README 9.6; Design Notes "Prepared caches"): builds <c>cache_db</c> with the M6d
    /// file procedure from <c>data_dir</c> (the dataset itself), with the <c>shard</c> table from the exact
    /// <c>stat</c>; then <c>PRAGMA wal_checkpoint(TRUNCATE)</c>, every connection disposed and
    /// <c>SqliteConnection.ClearAllPools()</c>. No ready signal, no records, exit code 0.</summary>
    public static void PrepCache(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant != "sqlite-file" || job.Lib != "none" || job.Run != 0 || job.Series.Cache is not null ||
            job.Series.Changes is not null || job.CacheDb is null)
        {
            throw new CheckFailedException($"prep-cache runs in sqlite-file/none, run 0, no series, with cache_db; " +
                                           $"got {job.Variant}/{job.Lib}/run {job.Run}/{job.Series}/{job.CacheDb}");
        }
        string cacheDb = job.CacheDb;
        if (SqliteDb.FileExists(cacheDb))
        {
            throw new CheckFailedException($"prep-cache: {cacheDb} or a side file exists");
        }
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));
        var watch = Stopwatch.StartNew();
        long busy, log, checkpointed;
        using (SqliteDb db = FileBuilder.Build(job.DataDir, job.ShardChars, cacheDb, sql, out _))
        {
            SqlCountCheck.Run(db, job.DatasetDir);
            using SqliteCommand cmd = db.Connection.CreateCommand();
            cmd.CommandText = "PRAGMA wal_checkpoint(TRUNCATE)";
            using SqliteDataReader r = cmd.ExecuteReader();
            r.Read();
            (busy, log, checkpointed) = (r.GetInt64(0), r.GetInt64(1), r.GetInt64(2));
        }
        SqliteConnection.ClearAllPools();
        if (busy != 0)
        {
            throw new CheckFailedException($"prep-cache: wal_checkpoint(TRUNCATE) busy {busy}");
        }
        string wal = cacheDb + "-wal";
        long walBytes = File.Exists(wal) ? new FileInfo(wal).Length : -1;
        if (walBytes > 0)
        {
            throw new CheckFailedException($"prep-cache: {wal} has {walBytes} bytes after the checkpoint");
        }
        Console.Error.WriteLine(
            $"prep-cache: {cacheDb} built from {job.DataDir} in {watch.Elapsed.TotalSeconds:F1} s, " +
            $"{new FileInfo(cacheDb).Length} bytes; wal_checkpoint(TRUNCATE) busy {busy}, log {log}, checkpointed " +
            $"{checkpointed}; all connections disposed, pools cleared; -wal {(walBytes < 0 ? "absent" : "0 bytes")}");
    }

    /// <summary>M6c in <c>sqlite-file</c>, cache × changes (README 10; sql/README.md "M6c and M6c-o"): <c>open</c>
    /// (open <c>cache_db</c>, <c>pragmas.sql</c>, prepare the statements), <c>stat_sweep</c>
    /// (<see cref="StatSweep"/>), <c>apply</c> (<c>BEGIN</c>; per changed shard: <c>delete_shard_*.sql</c>, parse
    /// the file, insert its rows, <c>update_shard.sql</c> with the exact <c>stat</c>; <c>COMMIT</c>); ready after the
    /// commit. After ready: <c>changed_shards</c> = <c>changes</c> and the first 10 neighbour queries (REQ-009).</summary>
    public static void M6c(BenchContext ctx)
    {
        Job job = ctx.Job;
        string cacheDb = CheckCacheJob(job);
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));

        long t0 = Stopwatch.GetTimestamp();
        using SqliteDb db = SqliteDb.Open(cacheDb, sql);
        using var rows = new RowInserter(db);
        using SqliteCommand deleteNodes = db.Prepare("delete_shard_nodes.sql", "shard");
        using SqliteCommand deleteEdges = db.Prepare("delete_shard_edges.sql", "shard");
        using SqliteCommand updateShard = db.Prepare("update_shard.sql", "size", "mtime_ns", "path");
        long t1 = Stopwatch.GetTimestamp();
        List<(string Path, FileStat Stat)> changed = StatSweep.Changed(db, job.DataDir, job.ShardChars);
        long t2 = Stopwatch.GetTimestamp();
        db.Exec("BEGIN");
        foreach (var (relative, _) in changed)
        {
            EntityKind kind = KindOf(relative);
            SqliteCommand delete = kind == EntityKind.Node ? deleteNodes : deleteEdges;
            delete.Parameters[":shard"].Value = relative;
            delete.ExecuteNonQuery();
            string path = Path.Combine(job.DataDir, relative);
            foreach (Entity entity in ShardParser.Parse(File.ReadAllBytes(path), kind, relative))
            {
                rows.Insert(entity, relative);
            }
            // As the reference (scripts/check_sql.py): the stat of the file after its rows are in.
            FileStat stat = Posix.Stat(Posix.Utf8Z(path));
            updateShard.Parameters[":size"].Value = stat.Size;
            updateShard.Parameters[":mtime_ns"].Value = stat.MtimeNs;
            updateShard.Parameters[":path"].Value = relative;
            updateShard.ExecuteNonQuery();
        }
        db.Exec("COMMIT");
        long t3 = Stopwatch.GetTimestamp();
        ReadyPoint ready = ctx.SignalReady();

        ctx.Records.SqliteVersion = db.Version();
        using (var queries = new SqlQueries(db))
        {
            CheckAfterReady("M6c", job, changed, id => queries.Visited(0, id).Count);
        }
        RecordWriter records = ctx.Records;
        records.Ms("t1", ready.T1Ms);
        records.Ms("open", Clock.Ms(t0, t1));
        records.Ms("stat_sweep", Clock.Ms(t1, t2));
        records.Ms("apply", Clock.Ms(t2, t3));
        records.Count("changed_shards", changed.Count);
    }

    /// <summary>M6c-o in <c>sqlite-file</c>, cache × changes (README 10): <c>read_rows</c> (open <c>cache_db</c>,
    /// <c>pragmas.sql</c>, <c>select_all_nodes.sql</c> and <c>select_all_edges.sql</c> into the in-memory store,
    /// indexes built), <c>stat_sweep</c> (<see cref="StatSweep"/>, <c>select_shards.sql</c>), <c>apply</c> (every
    /// changed shard reloaded into the store as in M4b); ready after the apply. M6c-o only reads the cache. After
    /// ready: count check, <c>changed_shards</c> = <c>changes</c> and the first 10 neighbour queries (REQ-009).</summary>
    public static void M6cO(BenchContext ctx)
    {
        Job job = ctx.Job;
        string cacheDb = CheckCacheJob(job);
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));

        long t0 = Stopwatch.GetTimestamp();
        using SqliteDb db = SqliteDb.Open(cacheDb, sql);
        var shards = new List<Shard>();
        ReadAll(db, "select_all_nodes.sql", EntityKind.Node, shards);
        ReadAll(db, "select_all_edges.sql", EntityKind.Edge, shards);
        Store store = Store.FromShards(job.ShardChars, [.. shards]);
        long t1 = Stopwatch.GetTimestamp();
        List<(string Path, FileStat Stat)> changed = StatSweep.Changed(db, job.DataDir, job.ShardChars);
        long t2 = Stopwatch.GetTimestamp();
        foreach (var (relative, _) in changed)
        {
            store.ReloadShard(job.DataDir, store.ShardsByPath[relative]);
        }
        long t3 = Stopwatch.GetTimestamp();
        ReadyPoint ready = ctx.SignalReady();

        ctx.Records.SqliteVersion = db.Version();
        CountCheck.Run(store, job.DatasetDir);
        CheckAfterReady("M6c-o", job, changed, id =>
            Guid.TryParseExact(id, "D", out Guid g) && store.GetNode(g) is not null
                ? Traversal.Neighbours(store, g).Count
                : throw new CheckFailedException($"neighbours check: M6c-o start id {id} is not a node of the store"));
        RecordWriter records = ctx.Records;
        records.Ms("t1", ready.T1Ms);
        records.Ms("read_rows", Clock.Ms(t0, t1));
        records.Ms("stat_sweep", Clock.Ms(t1, t2));
        records.Ms("apply", Clock.Ms(t2, t3));
        records.Count("changed_shards", changed.Count);
    }

    /// <summary>The job of an M6c or M6c-o configuration: <c>sqlite-file</c>, <c>lib</c> <c>none</c>, cache
    /// <c>cold</c> or <c>warm</c>, changes 1, 10 or 100, and the cache copy of the launcher (README 9.5).</summary>
    private static string CheckCacheJob(Job job)
    {
        if (job.Variant != "sqlite-file" || job.Lib != "none" || job.Series.Cache is not ("cold" or "warm") ||
            job.Series.Changes is not (1 or 10 or 100))
        {
            throw new CheckFailedException($"{job.Measurement} runs in sqlite-file/none with cache cold or warm and " +
                                           $"changes 1, 10 or 100, got {job.Variant}/{job.Lib}/{job.Series}");
        }
        if (job.CacheDb is null || !File.Exists(job.CacheDb))
        {
            throw new CheckFailedException($"{job.Measurement}: cache_db {job.CacheDb ?? "null"} is missing");
        }
        return job.CacheDb;
    }

    /// <summary>The checks after ready of M6c and M6c-o (REQ-009, README 9.4), untimed: <c>changed_shards</c> equals
    /// <c>changes</c>, the changed shards are those of <c>writes/m6c-&lt;changes&gt;.jsonl</c>, and the first 10 ids of
    /// <c>start/neighbours.txt</c> give the visited counts of <c>expected/visited.jsonl</c>.</summary>
    /// <param name="neighbours">The neighbours query on the model that is ready, returning the visited count.</param>
    private static void CheckAfterReady(string measurement, Job job, List<(string Path, FileStat Stat)> changed,
        Func<string, int> neighbours)
    {
        int changes = job.Series.Changes!.Value;
        if (changed.Count != changes)
        {
            throw new CheckFailedException($"changed check: {measurement} changed_shards {changed.Count} != changes " +
                                           $"{changes}");
        }
        var expected = WriteEntry.ReadList(job.DatasetDir, $"m6c-{changes}").Select(e => e.Shard)
            .Order(StringComparer.Ordinal).ToList();
        var actual = changed.Select(c => c.Path).Order(StringComparer.Ordinal).ToList();
        if (!actual.SequenceEqual(expected, StringComparer.Ordinal))
        {
            throw new CheckFailedException(
                $"changed check: {measurement} changed shards [{string.Join(", ", actual.Take(5))}...] are not the " +
                $"shards of writes/m6c-{changes}.jsonl");
        }
        QueryWorkload w = QueryWorkload.Load(job.DatasetDir)[0];
        int n = Math.Min(NeighbourChecks, w.StartIds.Length);
        for (int i = 0; i < n; i++)
        {
            int visited = neighbours(w.StartIds[i]);
            if (visited != w.Expected[i])
            {
                throw new CheckFailedException(
                    $"neighbours check: {measurement} {w.StartIds[i]}: visited {visited} != expected {w.Expected[i]}");
            }
        }
        Console.Error.WriteLine($"{measurement} check after ready: changed_shards {changed.Count} = changes " +
                                $"{changes} (the shards of writes/m6c-{changes}.jsonl); first {n} ids of " +
                                "start/neighbours.txt equal expected/visited.jsonl");
    }

    /// <summary>Reads all rows of <c>select_all_nodes.sql</c> or <c>select_all_edges.sql</c> (id order, which is
    /// file order, shard by shard) into shards appended to <paramref name="shards"/>.</summary>
    private static void ReadAll(SqliteDb db, string file, EntityKind kind, List<Shard> shards)
    {
        using SqliteCommand cmd = db.Prepare(file);
        using SqliteDataReader r = cmd.ExecuteReader();
        int shardColumn = r.GetOrdinal("shard");
        var reader = new RowReader(kind);
        var seen = new HashSet<string>(StringComparer.Ordinal);
        string? current = null;
        Shard? shard = null;
        var entities = new List<Entity>();
        while (r.Read())
        {
            string path = r.GetString(shardColumn);
            if (!string.Equals(path, current, StringComparison.Ordinal))
            {
                if (shard is not null)
                {
                    shard.Entities = [.. entities];
                    entities.Clear();
                }
                if (!seen.Add(path))
                {
                    throw new CheckFailedException($"read rows: {file}: the rows of {path} are not contiguous");
                }
                shard = new Shard(kind, ShardPrefix(kind, path));
                shards.Add(shard);
                current = path;
            }
            entities.Add(reader.Read(r));
        }
        if (shard is not null)
        {
            shard.Entities = [.. entities];
        }
    }

    /// <summary>The prefix of a shard path <c>nodes/&lt;prefix&gt;.jsonl</c> or <c>edges/&lt;prefix&gt;.jsonl</c>.</summary>
    private static string ShardPrefix(EntityKind kind, string path)
    {
        string prefix = Path.GetFileNameWithoutExtension(path);
        return Store.RelativePath(kind, prefix) == path
            ? prefix
            : throw new CheckFailedException($"{path} is not a {(kind == EntityKind.Node ? "node" : "edge")} shard path");
    }

    private static EntityKind KindOf(string path) =>
        path.StartsWith("nodes/", StringComparison.Ordinal) ? EntityKind.Node : EntityKind.Edge;

    /// <summary>The database of an M6d or M6w job, which must not exist yet (a new file for <c>sqlite-file</c>).</summary>
    private static string NewTarget(Job job)
    {
        string target = SqliteDb.Target(job);
        if (target != SqliteDb.Memory && SqliteDb.FileExists(target))
        {
            throw new CheckFailedException($"{job.Measurement}: {target} exists, the build needs a new file");
        }
        return target;
    }

    /// <summary><c>VmRSS</c> after <c>GC.Collect(2, GCCollectionMode.Forced, true, true)</c> (as README 10 M2).</summary>
    private static long RssAfterFullGc()
    {
        GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: true);
        return ProcStatus.VmRssBytes();
    }
}

/// <summary>The prepared statements of M6w on one connection: <c>m6w_update_*.sql</c> (<c>:updated</c>,
/// <c>:id</c>), <c>select_shard_*.sql</c> (<c>:shard</c>), and the untimed <c>old</c> check query per kind.</summary>
internal sealed class M6wStatements : IDisposable
{
    private readonly SqliteCommand updateNode;
    private readonly SqliteCommand updateEdge;
    private readonly SqliteCommand selectNodes;
    private readonly SqliteCommand selectEdges;
    private readonly SqliteCommand oldNode;
    private readonly SqliteCommand oldEdge;
    private readonly RowReader nodeRows = new(EntityKind.Node);
    private readonly RowReader edgeRows = new(EntityKind.Edge);

    public M6wStatements(SqliteDb db)
    {
        updateNode = db.Prepare("m6w_update_node.sql", "updated", "id");
        updateEdge = db.Prepare("m6w_update_edge.sql", "updated", "id");
        selectNodes = db.Prepare("select_shard_nodes.sql", "shard");
        selectEdges = db.Prepare("select_shard_edges.sql", "shard");
        oldNode = CheckQuery(db, "node");
        oldEdge = CheckQuery(db, "edge");
    }

    public (SqliteCommand Update, SqliteCommand Select, RowReader Reader) Of(EntityKind kind) =>
        kind == EntityKind.Node ? (updateNode, selectNodes, nodeRows) : (updateEdge, selectEdges, edgeRows);

    /// <summary>The <c>old</c> check before an applied change (README 6.4, 9.4; REQ-009), untimed: the row exists,
    /// is in the entry's shard, and its <c>updated</c> equals <c>old</c>.</summary>
    /// <exception cref="CheckFailedException">Reason <c>old check: ...</c>.</exception>
    public void CheckOld(WriteEntry entry)
    {
        SqliteCommand cmd = entry.Kind == EntityKind.Node ? oldNode : oldEdge;
        cmd.Parameters[":id"].Value = entry.IdText;
        string where = $"old check: m6w seq {entry.Seq}: {entry.KindName} {entry.IdText}";
        using SqliteDataReader r = cmd.ExecuteReader();
        if (!r.Read())
        {
            throw new CheckFailedException($"{where}: no such row");
        }
        string updated = r.GetString(0);
        string shard = r.GetString(1);
        if (shard != entry.Shard)
        {
            throw new CheckFailedException($"{where}: shard {shard} != {entry.Shard}");
        }
        if (updated != entry.OldText)
        {
            throw new CheckFailedException($"{where}: updated {updated} != old {entry.OldText}");
        }
    }

    public void Dispose()
    {
        foreach (SqliteCommand c in new[] { updateNode, updateEdge, selectNodes, selectEdges, oldNode, oldEdge })
        {
            c.Dispose();
        }
    }

    /// <summary>A check query (not shared SQL of a measured step): the row's <c>updated</c> and <c>shard</c>.</summary>
    private static SqliteCommand CheckQuery(SqliteDb db, string table)
    {
        SqliteCommand cmd = db.Connection.CreateCommand();
        cmd.CommandText = $"SELECT updated, shard FROM {table} WHERE id = :id";
        cmd.Parameters.Add(new SqliteParameter(":id", null));
        cmd.Prepare();
        return cmd;
    }
}
