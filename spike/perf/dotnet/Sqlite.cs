// Reusable SQLite layer of the C# spike (FEAT feat-1-spike-cs REQ-008, REQ-012 to REQ-014; spike/perf/README.md
// sections 8, 9.6, 10; spike/perf/sql/README.md), with Microsoft.Data.Sqlite. Used by M6 (Phase 140) and by M6d,
// M6w, M6c, M6c-o and prep-cache (Phase 145). The shared SQL files of <spike_perf_dir>/sql/ are read once per process
// (before any timed region) and executed unchanged: files with several statements (pragmas.sql, schema.sql,
// indexes.sql) as one command, every other file prepared once per connection. spike-bench check-sql (SqlCheck.cs) and
// scripts/check_sql.py are the reference for the build procedure.
//
// Rows are bound from parsed entities (Store.cs): M6 inserts from the loaded store, M6d, prep-cache and M6c insert
// the entities of a freshly parsed shard (ShardParser), so all of them share RowInserter and SqliteBuilder.
using System.Text;
using Microsoft.Data.Sqlite;

/// <summary>The shared SQL files (README 8), read once.</summary>
internal sealed class SqlDefinitions
{
    private readonly Dictionary<string, string> texts;

    private SqlDefinitions(Dictionary<string, string> texts)
    {
        this.texts = texts;
    }

    /// <summary>Reads every <c>*.sql</c> file of <paramref name="sqlDir"/> (<c>&lt;spike_perf_dir&gt;/sql</c>).</summary>
    public static SqlDefinitions Load(string sqlDir) => new(
        Directory.GetFiles(sqlDir, "*.sql")
            .ToDictionary(p => Path.GetFileName(p), File.ReadAllText, StringComparer.Ordinal));

    /// <summary>The text of one file, e.g. <c>insert_node.sql</c>.</summary>
    public string this[string file] =>
        texts.TryGetValue(file, out string? text) ? text : throw new FileNotFoundException($"sql/{file} is missing");
}

/// <summary>One open SQLite connection with <c>pragmas.sql</c> applied (sql/README.md build step 1, 2; M6c step 1).</summary>
internal sealed class SqliteDb : IDisposable
{
    /// <summary>The target of <c>sqlite-mem</c>.</summary>
    public const string Memory = ":memory:";

    private SqliteDb(SqliteConnection connection, SqlDefinitions sql)
    {
        Connection = connection;
        Sql = sql;
    }

    public SqliteConnection Connection { get; }

    public SqlDefinitions Sql { get; }

    /// <summary>The database of a variant (README 9.3 <c>work_dir</c>): <c>:memory:</c> for <c>sqlite-mem</c>,
    /// <c>&lt;work_dir&gt;/db.sqlite</c> for <c>sqlite-file</c>.</summary>
    public static string Target(Job job) => job.Variant switch
    {
        "sqlite-mem" => Memory,
        "sqlite-file" => Path.Combine(job.WorkDir, "db.sqlite"),
        _ => throw new CheckFailedException($"{job.Measurement} has no variant {job.Variant}"),
    };

    /// <summary>Opens <paramref name="target"/> (<c>:memory:</c> or a file, created if missing) and executes
    /// <c>pragmas.sql</c> outside a transaction.</summary>
    public static SqliteDb Open(string target, SqlDefinitions sql)
    {
        var connection = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = target }.ToString());
        try
        {
            connection.Open();
            var db = new SqliteDb(connection, sql);
            db.ExecFile("pragmas.sql");
            return db;
        }
        catch
        {
            connection.Dispose();
            throw;
        }
    }

    /// <summary>Executes SQL text as one command (all of its statements).</summary>
    public void Exec(string text)
    {
        using SqliteCommand cmd = Connection.CreateCommand();
        cmd.CommandText = text;
        cmd.ExecuteNonQuery();
    }

    /// <summary>Executes a shared SQL file as one command (<c>pragmas.sql</c>, <c>schema.sql</c>,
    /// <c>indexes.sql</c>).</summary>
    public void ExecFile(string file) => Exec(Sql[file]);

    /// <summary>Prepares a one-statement shared SQL file with its <c>:name</c> parameters (values <c>null</c>).</summary>
    public SqliteCommand Prepare(string file, params string[] parameters)
    {
        SqliteCommand cmd = Connection.CreateCommand();
        cmd.CommandText = Sql[file];
        foreach (string p in parameters)
        {
            cmd.Parameters.Add(new SqliteParameter(":" + p, null));
        }
        cmd.Prepare();
        return cmd;
    }

    /// <summary><c>select sqlite_version()</c> (README 8: recorded in <c>params.sqlite_version</c>).</summary>
    public string Version()
    {
        using SqliteCommand cmd = Connection.CreateCommand();
        cmd.CommandText = "select sqlite_version()";
        return (string)cmd.ExecuteScalar()!;
    }

    /// <summary>README 12.2 <c>file_size</c>: the database file plus its <c>-wal</c> and <c>-journal</c> files
    /// (missing files count 0).</summary>
    public static long FileSize(string dbPath) =>
        new[] { dbPath, dbPath + "-wal", dbPath + "-journal" }.Sum(p => File.Exists(p) ? new FileInfo(p).Length : 0);

    /// <summary>Whether a file database or one of its side files exists (the build needs a new file).</summary>
    public static bool FileExists(string dbPath) =>
        File.Exists(dbPath) || File.Exists(dbPath + "-wal") || File.Exists(dbPath + "-journal");

    /// <summary>Closes the connection for real: Microsoft.Data.Sqlite pools connections, so the pool of this
    /// connection is cleared first (README 9.6).</summary>
    public void Dispose()
    {
        SqliteConnection.ClearPool(Connection);
        Connection.Dispose();
    }
}

/// <summary>The prepared <c>insert_node.sql</c> and <c>insert_edge.sql</c> of one connection, bound from parsed
/// entities (sql/README.md: <c>attrs</c> the canonical JSON text, <c>description</c> and <c>ref</c> <c>NULL</c> when
/// absent, <c>directed</c> 1 for true, timestamps as their raw 24 characters, ids in lowercase <c>D</c> format).</summary>
internal sealed class RowInserter : IDisposable
{
    private static readonly string[] NodeColumns =
        ["id", "shard", "type", "schema_version", "created", "updated", "name", "description", "ref", "attrs"];

    private static readonly string[] EdgeColumns =
        ["id", "shard", "type", "src", "dst", "directed", "schema_version", "created", "updated", "attrs"];

    // Boxed once: schema_version is 1 for every entity (README 4.4), directed is true for every edge.
    private static readonly object[] SmallInts = [0L, 1L, 2L];
    private const string EmptyAttrs = "{}";

    private readonly SqliteCommand node;
    private readonly SqliteCommand edge;
    private readonly SqliteParameter[] n;
    private readonly SqliteParameter[] e;

    public RowInserter(SqliteDb db)
    {
        node = db.Prepare("insert_node.sql", NodeColumns);
        edge = db.Prepare("insert_edge.sql", EdgeColumns);
        n = [.. NodeColumns.Select(c => node.Parameters[":" + c])];
        e = [.. EdgeColumns.Select(c => edge.Parameters[":" + c])];
    }

    /// <summary>Inserts one entity of shard <paramref name="shardPath"/> (<c>nodes/0a3.jsonl</c>).</summary>
    public void Insert(Entity entity, string shardPath)
    {
        if (entity is Node x)
        {
            n[0].Value = x.Id.ToString("D");
            n[1].Value = shardPath;
            n[2].Value = x.Type;
            n[3].Value = Int(x.SchemaVersion);
            n[4].Value = x.Created.ToString();
            n[5].Value = x.Updated.ToString();
            n[6].Value = x.Name;
            n[7].Value = (object?)x.Description ?? DBNull.Value;
            n[8].Value = (object?)x.Ref ?? DBNull.Value;
            n[9].Value = AttrsText(x.Attrs);
            node.ExecuteNonQuery();
        }
        else
        {
            var y = (Edge)entity;
            e[0].Value = y.Id.ToString("D");
            e[1].Value = shardPath;
            e[2].Value = y.Type;
            e[3].Value = y.Src.ToString("D");
            e[4].Value = y.Dst.ToString("D");
            e[5].Value = SmallInts[y.Directed ? 1 : 0];
            e[6].Value = Int(y.SchemaVersion);
            e[7].Value = y.Created.ToString();
            e[8].Value = y.Updated.ToString();
            e[9].Value = AttrsText(y.Attrs);
            edge.ExecuteNonQuery();
        }
    }

    public void Dispose()
    {
        node.Dispose();
        edge.Dispose();
    }

    private static object Int(int value) => (uint)value < SmallInts.Length ? SmallInts[value] : (long)value;

    // The raw attrs of a canonical line are the canonical JSON text of the object (README 5).
    private static string AttrsText(byte[] attrs) =>
        ReferenceEquals(attrs, Attrs.Empty) ? EmptyAttrs : Encoding.UTF8.GetString(attrs);
}

/// <summary>The build procedure of sql/README.md, steps 3 to 6, on an open connection: <c>schema.sql</c>, the prepared
/// inserts, entity rows in file order with a <c>COMMIT</c>/<c>BEGIN</c> after every 100 000 entity rows, one
/// <c>shard</c> row after the rows of each shard, then <c>indexes.sql</c> in one transaction.</summary>
internal sealed class SqliteBuilder : IDisposable
{
    /// <summary>Entity rows per transaction (sql/README.md step 5; <c>shard</c> rows do not count).</summary>
    public const int RowsPerTransaction = 100_000;

    private readonly SqliteDb db;
    private readonly RowInserter rows;
    private readonly SqliteCommand shard;
    private readonly SqliteParameter shardPath;
    private readonly SqliteParameter shardSize;
    private readonly SqliteParameter shardMtime;

    /// <summary>Steps 3 to 5 start: creates the tables, prepares the inserts and begins the first transaction.</summary>
    public SqliteBuilder(SqliteDb db)
    {
        this.db = db;
        db.ExecFile("schema.sql");
        rows = new RowInserter(db);
        shard = db.Prepare("insert_shard.sql", "path", "size", "mtime_ns");
        shardPath = shard.Parameters[":path"];
        shardSize = shard.Parameters[":size"];
        shardMtime = shard.Parameters[":mtime_ns"];
        db.Exec("BEGIN");
    }

    /// <summary>Entity rows inserted so far.</summary>
    public long Rows { get; private set; }

    /// <summary>Inserts one entity row; commits and begins again after every 100 000 entity rows.</summary>
    public void Insert(Entity entity, string shardPath)
    {
        rows.Insert(entity, shardPath);
        if (++Rows % RowsPerTransaction == 0)
        {
            db.Exec("COMMIT");
            db.Exec("BEGIN");
        }
    }

    /// <summary>Inserts the <c>shard</c> row of a shard file after its entity rows.</summary>
    public void InsertShard(string path, FileStat stat)
    {
        shardPath.Value = path;
        shardSize.Value = stat.Size;
        shardMtime.Value = stat.MtimeNs;
        shard.ExecuteNonQuery();
    }

    /// <summary>Step 5 end and step 6: <c>COMMIT</c>, then <c>indexes.sql</c> in its own transaction.</summary>
    public void Finish()
    {
        db.Exec("COMMIT");
        db.Exec("BEGIN");
        db.ExecFile("indexes.sql");
        db.Exec("COMMIT");
    }

    public void Dispose()
    {
        rows.Dispose();
        shard.Dispose();
    }

    /// <summary>M6 build (README 10): opens <paramref name="target"/> and runs the whole build procedure with the
    /// rows of the loaded store, shard by shard in the store's file order (node shards, then edge shards; lines in
    /// file order); the <c>shard</c> rows get the exact <c>stat</c> of the shard files in <paramref name="dataDir"/>,
    /// taken at build time. Ends after the index creation.</summary>
    public static SqliteDb FromStore(Store store, string dataDir, string target, SqlDefinitions sql)
    {
        SqliteDb db = SqliteDb.Open(target, sql);
        try
        {
            using (var builder = new SqliteBuilder(db))
            {
                foreach (Shard s in store.Shards)
                {
                    foreach (Entity entity in s.Entities)
                    {
                        builder.Insert(entity, s.RelativePath);
                    }
                    builder.InsertShard(s.RelativePath, Posix.Stat(Posix.Utf8Z(Path.Combine(dataDir, s.RelativePath))));
                }
                builder.Finish();
            }
            return db;
        }
        catch
        {
            db.Dispose();
            throw;
        }
    }
}

/// <summary>The build procedure with rows parsed from the JSONL files (M6d, M6w setup, prep-cache; sql/README.md
/// "Build procedure", scripts/check_sql.py <c>build</c>).</summary>
internal static class FileBuilder
{
    /// <summary>Opens <paramref name="target"/> and runs the whole build procedure: every shard of the known shard
    /// file list of <paramref name="dataDir"/> (node shards, then edge shards, file-name order) is read, parsed with
    /// <see cref="ShardParser"/> and inserted line by line; its <c>shard</c> row gets the exact <c>stat</c> of the
    /// file. Ends after the index creation.</summary>
    /// <param name="firstOpenNs">The clock read before opening the first shard file (README 12.2 M6d
    /// <c>load_phase</c>).</param>
    public static SqliteDb Build(string dataDir, int shardChars, string target, SqlDefinitions sql,
        out long firstOpenNs)
    {
        var list = Store.ListShards(dataDir, shardChars);
        SqliteDb db = SqliteDb.Open(target, sql);
        try
        {
            using (var builder = new SqliteBuilder(db))
            {
                firstOpenNs = System.Diagnostics.Stopwatch.GetTimestamp();
                foreach (var (kind, prefix) in list)
                {
                    string relative = Store.RelativePath(kind, prefix);
                    string path = Path.Combine(dataDir, relative);
                    foreach (Entity entity in ShardParser.Parse(File.ReadAllBytes(path), kind, relative))
                    {
                        builder.Insert(entity, relative);
                    }
                    builder.InsertShard(relative, Posix.Stat(Posix.Utf8Z(path)));
                }
                builder.Finish();
            }
            return db;
        }
        catch
        {
            db.Dispose();
            throw;
        }
    }
}

/// <summary>Row counts of a database against <c>expected/counts.json</c> (README 9.4, as scripts/check_sql.py
/// <c>counts</c>): <c>node</c>, <c>edge</c> and <c>shard</c> rows. Untimed; the count queries are check queries, not
/// shared SQL of a measured step.</summary>
internal static class SqlCountCheck
{
    /// <exception cref="CheckFailedException">A count differs (reason <c>count check: ...</c>).</exception>
    public static void Run(SqliteDb db, string datasetDir)
    {
        using var doc = System.Text.Json.JsonDocument.Parse(
            File.ReadAllBytes(Path.Combine(datasetDir, "expected", "counts.json")));
        var c = doc.RootElement;
        long[] expected =
        [
            c.GetProperty("nodes").GetInt64(), c.GetProperty("edges").GetInt64(),
            c.GetProperty("node_shards").GetInt64() + c.GetProperty("edge_shards").GetInt64(),
        ];
        string[] tables = ["node", "edge", "shard"];
        var problems = new List<string>();
        for (int i = 0; i < tables.Length; i++)
        {
            using SqliteCommand cmd = db.Connection.CreateCommand();
            cmd.CommandText = $"select count(*) from {tables[i]}";
            long actual = (long)cmd.ExecuteScalar()!;
            if (actual != expected[i])
            {
                problems.Add($"{tables[i]} rows {actual} != expected {expected[i]}");
            }
        }
        if (problems.Count > 0)
        {
            throw new CheckFailedException($"count check: {string.Join("; ", problems)}");
        }
    }
}

/// <summary>Reads rows of <c>select_shard_*.sql</c> (M6w read-back) and <c>select_all_*.sql</c> (M6c-o) into
/// entities, so the canonical serializer and the store take them as parsed lines. The column ordinals are resolved by
/// name once per command.</summary>
internal sealed class RowReader
{
    private readonly EntityKind kind;
    private int[]? ordinals;

    public RowReader(EntityKind kind)
    {
        this.kind = kind;
    }

    private static readonly string[] NodeColumns =
        ["id", "type", "schema_version", "created", "updated", "name", "description", "ref", "attrs"];

    private static readonly string[] EdgeColumns =
        ["id", "type", "src", "dst", "directed", "schema_version", "created", "updated", "attrs"];

    /// <summary>The entity of the current row.</summary>
    public Entity Read(SqliteDataReader r)
    {
        string[] columns = kind == EntityKind.Node ? NodeColumns : EdgeColumns;
        int[] o = ordinals ??= [.. columns.Select(r.GetOrdinal)];
        if (kind == EntityKind.Node)
        {
            return new Node
            {
                Id = ParseGuid(r.GetString(o[0])),
                Type = string.Intern(r.GetString(o[1])),
                SchemaVersion = r.GetInt32(o[2]),
                Created = Time(r.GetString(o[3])),
                Updated = Time(r.GetString(o[4])),
                Name = r.GetString(o[5]),
                Description = r.IsDBNull(o[6]) ? null : r.GetString(o[6]),
                Ref = r.IsDBNull(o[7]) ? null : r.GetString(o[7]),
                Attrs = AttrsOf(r.GetString(o[8])),
            };
        }
        return new Edge
        {
            Id = ParseGuid(r.GetString(o[0])),
            Type = string.Intern(r.GetString(o[1])),
            Src = ParseGuid(r.GetString(o[2])),
            Dst = ParseGuid(r.GetString(o[3])),
            Directed = r.GetInt64(o[4]) != 0,
            SchemaVersion = r.GetInt32(o[5]),
            Created = Time(r.GetString(o[6])),
            Updated = Time(r.GetString(o[7])),
            Attrs = AttrsOf(r.GetString(o[8])),
        };
    }

    private static Guid ParseGuid(string text) =>
        Guid.TryParseExact(text, "D", out Guid id) ? id : throw new CheckFailedException($"row: invalid id '{text}'");

    private static Timestamp Time(string text)
    {
        Span<byte> utf8 = stackalloc byte[Timestamp.Length];
        return text.Length == Timestamp.Length && Encoding.ASCII.GetBytes(text, utf8) == Timestamp.Length
            ? Timestamp.FromUtf8(utf8)
            : throw new CheckFailedException($"row: invalid timestamp '{text}'");
    }

    // The attrs column holds the canonical JSON text of the object (README 5), the same bytes as in the line.
    private static byte[] AttrsOf(string text) => text == "{}" ? Attrs.Empty : Encoding.UTF8.GetBytes(text);
}

/// <summary>The stat sweep of M6c and M6c-o (sql/README.md "M6c and M6c-o" step 2, scripts/check_sql.py <c>m6c</c>):
/// <c>select_shards.sql</c> gives the recorded <c>(path, size, mtime_ns)</c>; every shard file of the known shard
/// file list of <c>data_dir</c> (directory listing) is changed when its exact <c>stat</c> (<c>st_size</c>,
/// <c>st_mtime_ns</c>, REQ-006) differs from the recorded values.</summary>
internal static class StatSweep
{
    /// <returns>The changed shards in known-shard-list order, with the <c>stat</c> taken by the sweep.</returns>
    /// <exception cref="CheckFailedException">A shard file has no recorded row, or a recorded shard has no file.</exception>
    public static List<(string Path, FileStat Stat)> Changed(SqliteDb db, string dataDir, int shardChars)
    {
        var recorded = new Dictionary<string, FileStat>(StringComparer.Ordinal);
        using (SqliteCommand cmd = db.Prepare("select_shards.sql"))
        using (SqliteDataReader r = cmd.ExecuteReader())
        {
            while (r.Read())
            {
                recorded[r.GetString(0)] = new FileStat(r.GetInt64(1), r.GetInt64(2));
            }
        }
        var changed = new List<(string, FileStat)>();
        var files = Store.ListShards(dataDir, shardChars);
        foreach (var (kind, prefix) in files)
        {
            string relative = Store.RelativePath(kind, prefix);
            FileStat stat = Posix.Stat(Posix.Utf8Z(Path.Combine(dataDir, relative)));
            if (!recorded.TryGetValue(relative, out FileStat known))
            {
                throw new CheckFailedException($"stat sweep: {relative} has no row in table shard");
            }
            if (stat != known)
            {
                changed.Add((relative, stat));
            }
        }
        if (files.Count != recorded.Count)
        {
            throw new CheckFailedException(
                $"stat sweep: table shard has {recorded.Count} rows, data_dir has {files.Count} shard files");
        }
        return changed;
    }
}

/// <summary>The M5 queries in SQL (<c>query_neighbours.sql</c>, <c>query_hop2.sql</c>, <c>query_hop3.sql</c>), prepared
/// once on one connection, in the order of <see cref="QueryWorkload.Names"/>.</summary>
internal sealed class SqlQueries : IDisposable
{
    private readonly SqliteCommand[] commands;
    private readonly SqliteParameter[] starts;

    public SqlQueries(SqliteDb db)
    {
        commands = [.. QueryWorkload.Names.Select(q => db.Prepare($"query_{q}.sql", "start"))];
        starts = [.. commands.Select(c => c.Parameters[":start"])];
    }

    /// <summary>Runs query <paramref name="query"/> (index into <see cref="QueryWorkload.Names"/>) for one start id
    /// and returns the visited node ids (one row each, distinct, start excluded).</summary>
    public List<string> Visited(int query, string startId)
    {
        starts[query].Value = startId;
        var ids = new List<string>();
        using SqliteDataReader r = commands[query].ExecuteReader();
        while (r.Read())
        {
            ids.Add(r.GetString(0));
        }
        return ids;
    }

    public void Dispose()
    {
        foreach (SqliteCommand c in commands)
        {
            c.Dispose();
        }
    }
}
