// Check of the shared SQL definitions with Microsoft.Data.Sqlite (FEAT feat-3-spike-base, Task 120.160, ACC-011).
// Not benchmark code: it runs the same steps as spike/perf/scripts/check_sql.py, following spike/perf/sql/README.md:
// build :memory: and file databases from the JSONL files, check the row counts, run the M5 queries in SQL for every
// start id against expected/visited.jsonl, serialize all rows back to the shard bytes, apply writes/m6w.jsonl with
// read-back, and reconcile the file database (M6c) with a hard-linked run copy changed by writes/m6c-10.jsonl.
//   spike-bench check-sql <sql_dir> <tmp_dir> <dataset_dir>...
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

internal static class SqlCheck
{
    private const int Batch = 100_000;

    private static readonly string[] Queries = ["neighbours", "hop2", "hop3"];

    private static string sqlDir = "";

    public static int Run(string[] args)
    {
        if (args.Length < 3)
        {
            Console.Error.WriteLine("usage: spike-bench check-sql <sql_dir> <tmp_dir> <dataset_dir>...");
            return 2;
        }
        sqlDir = args[0];
        int passed = 0;
        foreach (string dataset in args[2..])
        {
            passed += new Check(dataset, args[1]).Run() ? 1 : 0;
        }
        Console.WriteLine($"{passed} of {args.Length - 2} datasets pass");
        return passed == args.Length - 2 ? 0 : 1;
    }

    private static string Sql(string name) => File.ReadAllText(Path.Combine(sqlDir, name));

    // Hard links for the run copy (README section 9.5); DllImport needs no unsafe code (project settings unchanged).
    [DllImport("libc", EntryPoint = "link", SetLastError = true)]
    private static extern int Link(string oldPath, string newPath);

    private static long MtimeNs(string path) =>
        (File.GetLastWriteTimeUtc(path).Ticks - DateTime.UnixEpoch.Ticks) * 100;

    /// <summary>nodes/ shards in path order, then edges/ shards in path order.</summary>
    private static List<string> ShardFiles(string dataDir) =>
        new[] { "nodes", "edges" }
            .SelectMany(kind => Directory.GetFiles(Path.Combine(dataDir, kind), "*.jsonl")
                .Select(p => $"{kind}/{Path.GetFileName(p)}")
                .Order(StringComparer.Ordinal))
            .ToList();

    private static List<byte[]> Lines(string path)
    {
        var data = File.ReadAllBytes(path);
        var lines = new List<byte[]>();
        int start = 0;
        for (int i = 0; i < data.Length; i++)
        {
            if (data[i] == (byte)'\n')
            {
                lines.Add(data[start..i]);
                start = i + 1;
            }
        }
        return lines;
    }

    private static SqliteConnection Connect(string target)
    {
        var conn = new SqliteConnection($"Data Source={target}");
        conn.Open();
        Exec(conn, Sql("pragmas.sql"));
        return conn;
    }

    private static void Exec(SqliteConnection conn, string text)
    {
        using var cmd = conn.CreateCommand();
        cmd.CommandText = text;
        cmd.ExecuteNonQuery();
    }

    private static SqliteCommand Prepare(SqliteConnection conn, string file, params string[] parameters)
    {
        var cmd = conn.CreateCommand();
        cmd.CommandText = Sql(file);
        foreach (string p in parameters)
        {
            cmd.Parameters.Add(new SqliteParameter(":" + p, null));
        }
        cmd.Prepare();
        return cmd;
    }

    private static readonly string[] NodeParams =
        ["id", "shard", "type", "schema_version", "created", "updated", "name", "description", "ref", "attrs"];

    private static readonly string[] EdgeParams =
        ["id", "shard", "type", "src", "dst", "directed", "schema_version", "created", "updated", "attrs"];

    /// <summary>Binds one JSONL line to insert_node.sql or insert_edge.sql and executes it.</summary>
    private static void Insert(SqliteCommand cmd, bool isNode, string shard, byte[] line)
    {
        using var doc = JsonDocument.Parse(line);
        var e = doc.RootElement;
        foreach (string p in isNode ? NodeParams : EdgeParams)
        {
            object? value = p switch
            {
                "shard" => shard,
                "attrs" => e.GetProperty("attrs").GetRawText(),
                "schema_version" => e.GetProperty(p).GetInt64(),
                "directed" => e.GetProperty(p).GetBoolean() ? 1L : 0L,
                "description" or "ref" => e.TryGetProperty(p, out var v) ? v.GetString() : null,
                _ => e.GetProperty(p).GetString(),
            };
            cmd.Parameters[":" + p].Value = value ?? DBNull.Value;
        }
        cmd.ExecuteNonQuery();
    }

    private static SqliteConnection Build(string target, string dataDir)
    {
        var conn = Connect(target);
        Exec(conn, Sql("schema.sql"));
        using var node = Prepare(conn, "insert_node.sql", NodeParams);
        using var edge = Prepare(conn, "insert_edge.sql", EdgeParams);
        using var shardCmd = Prepare(conn, "insert_shard.sql", "path", "size", "mtime_ns");
        Exec(conn, "BEGIN");
        long rows = 0;
        foreach (string shard in ShardFiles(dataDir))
        {
            bool isNode = shard.StartsWith("nodes/", StringComparison.Ordinal);
            string path = Path.Combine(dataDir, shard);
            foreach (var line in Lines(path))
            {
                Insert(isNode ? node : edge, isNode, shard, line);
                if (++rows % Batch == 0)
                {
                    Exec(conn, "COMMIT");
                    Exec(conn, "BEGIN");
                }
            }
            shardCmd.Parameters[":path"].Value = shard;
            shardCmd.Parameters[":size"].Value = new FileInfo(path).Length;
            shardCmd.Parameters[":mtime_ns"].Value = MtimeNs(path);
            shardCmd.ExecuteNonQuery();
        }
        Exec(conn, "COMMIT");
        Exec(conn, "BEGIN");
        Exec(conn, Sql("indexes.sql"));
        Exec(conn, "COMMIT");
        return conn;
    }

    private static void JsonString(StringBuilder sb, string s)
    {
        sb.Append('"');
        foreach (char c in s)
        {
            if (c is '"' or '\\')
            {
                sb.Append('\\');
            }
            sb.Append(c);
        }
        sb.Append('"');
    }

    /// <summary>Serializes the rows of a select_shard_* or select_all_* reader canonically (skip = shard column).</summary>
    private static byte[] Serialize(SqliteDataReader r, int skipColumn)
    {
        var sb = new StringBuilder();
        while (r.Read())
        {
            sb.Append('{');
            bool first = true;
            for (int i = 0; i < r.FieldCount; i++)
            {
                string name = r.GetName(i);
                if (i == skipColumn || r.IsDBNull(i))
                {
                    continue;
                }
                if (!first)
                {
                    sb.Append(',');
                }
                first = false;
                JsonString(sb, name);
                sb.Append(':');
                switch (name)
                {
                    case "attrs":
                        sb.Append(r.GetString(i));
                        break;
                    case "directed":
                        sb.Append(r.GetInt64(i) != 0 ? "true" : "false");
                        break;
                    case "schema_version":
                        sb.Append(r.GetInt64(i));
                        break;
                    default:
                        JsonString(sb, r.GetString(i));
                        break;
                }
            }
            sb.Append("}\n");
        }
        return Encoding.ASCII.GetBytes(sb.ToString());
    }

    private sealed class Check(string dataset, string tmpRoot)
    {
        private readonly List<string> errors = [];
        private readonly List<(string Start, string Query, long Visited)> visited = Lines(
                Path.Combine(dataset, "expected/visited.jsonl"))
            .Select(l =>
            {
                using var d = JsonDocument.Parse(l);
                var e = d.RootElement;
                return (e.GetProperty("start_id").GetString()!, e.GetProperty("query").GetString()!,
                    e.GetProperty("visited").GetInt64());
            })
            .ToList();

        private void Fail(string message)
        {
            errors.Add(message);
            if (errors.Count <= 20)
            {
                Console.WriteLine($"  FAIL {message}");
            }
        }

        private void RunQueries(SqliteConnection conn, string label, IEnumerable<(string Start, string Query, long Visited)> expected)
        {
            var commands = Queries.ToDictionary(q => q, q => Prepare(conn, $"query_{q}.sql", "start"));
            foreach (var (start, query, count) in expected)
            {
                var cmd = commands[query];
                cmd.Parameters[":start"].Value = start;
                long rows = 0;
                using (var r = cmd.ExecuteReader())
                {
                    while (r.Read())
                    {
                        rows++;
                    }
                }
                if (rows != count)
                {
                    Fail($"{label}: {query} {start}: {rows} rows, expected {count}");
                }
            }
            foreach (var c in commands.Values)
            {
                c.Dispose();
            }
        }

        private void Counts(SqliteConnection conn, string label)
        {
            using var doc = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(dataset, "expected/counts.json")));
            var c = doc.RootElement;
            long[] expected =
            [
                c.GetProperty("nodes").GetInt64(), c.GetProperty("edges").GetInt64(),
                c.GetProperty("node_shards").GetInt64() + c.GetProperty("edge_shards").GetInt64(),
            ];
            long[] actual = new[] { "node", "edge", "shard" }.Select(t =>
            {
                using var cmd = conn.CreateCommand();
                cmd.CommandText = $"select count(*) from {t}";
                return (long)cmd.ExecuteScalar()!;
            }).ToArray();
            if (!actual.SequenceEqual(expected))
            {
                Fail($"{label}: row counts {string.Join(",", actual)}, expected {string.Join(",", expected)}");
            }
        }

        private void SelectAll(SqliteConnection conn)
        {
            foreach (string table in new[] { "nodes", "edges" })
            {
                var expected = ShardFiles(dataset).Where(s => s.StartsWith(table + "/", StringComparison.Ordinal))
                    .SelectMany(s => File.ReadAllBytes(Path.Combine(dataset, s))).ToArray();
                using var cmd = Prepare(conn, $"select_all_{table}.sql");
                using var r = cmd.ExecuteReader();
                if (!Serialize(r, 1).AsSpan().SequenceEqual(expected))
                {
                    Fail($"select_all_{table}.sql: serialized rows differ from the shard files");
                }
            }
        }

        private static byte[] Replace(byte[] content, string id, string oldValue, string newValue)
        {
            string s = Encoding.ASCII.GetString(content);
            int start = s.IndexOf($"\"id\":\"{id}\",", StringComparison.Ordinal);
            int end = s.IndexOf('\n', start);
            string line = s[start..end].Replace($"\"updated\":\"{oldValue}\"", $"\"updated\":\"{newValue}\"", StringComparison.Ordinal);
            return Encoding.ASCII.GetBytes(s[..start] + line + s[end..]);
        }

        private static List<JsonElement> Entries(string path) =>
            Lines(path).Select(l => JsonDocument.Parse(l).RootElement).ToList();

        private void M6w(SqliteConnection conn)
        {
            var shards = new Dictionary<string, byte[]>();
            var entries = Entries(Path.Combine(dataset, "writes/m6w.jsonl"));
            foreach (var e in entries)
            {
                string kind = e.GetProperty("kind").GetString()!;
                string shard = e.GetProperty("shard").GetString()!;
                string table = kind == "node" ? "nodes" : "edges";
                using (var update = Prepare(conn, $"m6w_update_{kind}.sql", "updated", "id"))
                {
                    update.Parameters[":updated"].Value = e.GetProperty("new").GetString();
                    update.Parameters[":id"].Value = e.GetProperty("id").GetString();
                    update.ExecuteNonQuery();
                }
                var old = shards.TryGetValue(shard, out var b) ? b : File.ReadAllBytes(Path.Combine(dataset, shard));
                shards[shard] = Replace(old, e.GetProperty("id").GetString()!, e.GetProperty("old").GetString()!,
                    e.GetProperty("new").GetString()!);
                using var select = Prepare(conn, $"select_shard_{table}.sql", "shard");
                select.Parameters[":shard"].Value = shard;
                using var r = select.ExecuteReader();
                if (!Serialize(r, -1).AsSpan().SequenceEqual(shards[shard]))
                {
                    Fail($"m6w: seq {e.GetProperty("seq").GetInt64()}: shard {shard} read back differs");
                }
            }
            Console.WriteLine($"  m6w: {entries.Count} updates read back {(errors.Count == 0 ? "byte-identical" : "with errors")}");
        }

        private void M6c(string dbPath, string work)
        {
            string data = Path.Combine(work, "data");
            foreach (string kind in new[] { "nodes", "edges" })
            {
                Directory.CreateDirectory(Path.Combine(data, kind));
                foreach (string p in Directory.GetFiles(Path.Combine(dataset, kind), "*.jsonl"))
                {
                    if (Link(p, Path.Combine(data, kind, Path.GetFileName(p))) != 0)
                    {
                        throw new IOException($"link failed: errno {Marshal.GetLastWin32Error()}");
                    }
                }
            }
            var entries = Entries(Path.Combine(dataset, "writes/m6c-10.jsonl"));
            foreach (var e in entries)
            {
                string path = Path.Combine(data, e.GetProperty("shard").GetString()!);
                var content = Replace(File.ReadAllBytes(path), e.GetProperty("id").GetString()!,
                    e.GetProperty("old").GetString()!, e.GetProperty("new").GetString()!);
                File.WriteAllBytes(path + ".tmp", content);
                File.Move(path + ".tmp", path, true);
            }

            using var conn = Connect(dbPath);
            var recorded = new Dictionary<string, (long, long)>();
            using (var cmd = Prepare(conn, "select_shards.sql"))
            using (var r = cmd.ExecuteReader())
            {
                while (r.Read())
                {
                    recorded[r.GetString(0)] = (r.GetInt64(1), r.GetInt64(2));
                }
            }
            var changed = ShardFiles(data).Where(s =>
            {
                string p = Path.Combine(data, s);
                return recorded[s] != (new FileInfo(p).Length, MtimeNs(p));
            }).ToList();
            var expected = entries.Select(e => e.GetProperty("shard").GetString()!).Order(StringComparer.Ordinal);
            if (!changed.Order(StringComparer.Ordinal).SequenceEqual(expected))
            {
                Fail($"m6c: stat sweep found {changed.Count} changed shards");
            }

            using var node = Prepare(conn, "insert_node.sql", NodeParams);
            using var edge = Prepare(conn, "insert_edge.sql", EdgeParams);
            using var update = Prepare(conn, "update_shard.sql", "size", "mtime_ns", "path");
            Exec(conn, "BEGIN");
            foreach (string shard in changed)
            {
                bool isNode = shard.StartsWith("nodes/", StringComparison.Ordinal);
                using (var delete = Prepare(conn, $"delete_shard_{(isNode ? "nodes" : "edges")}.sql", "shard"))
                {
                    delete.Parameters[":shard"].Value = shard;
                    delete.ExecuteNonQuery();
                }
                string path = Path.Combine(data, shard);
                foreach (var line in Lines(path))
                {
                    Insert(isNode ? node : edge, isNode, shard, line);
                }
                update.Parameters[":size"].Value = new FileInfo(path).Length;
                update.Parameters[":mtime_ns"].Value = MtimeNs(path);
                update.Parameters[":path"].Value = shard;
                update.ExecuteNonQuery();
            }
            Exec(conn, "COMMIT");
            foreach (string shard in changed)
            {
                bool isNode = shard.StartsWith("nodes/", StringComparison.Ordinal);
                using var select = Prepare(conn, $"select_shard_{(isNode ? "nodes" : "edges")}.sql", "shard");
                select.Parameters[":shard"].Value = shard;
                using var r = select.ExecuteReader();
                if (!Serialize(r, -1).AsSpan().SequenceEqual(File.ReadAllBytes(Path.Combine(data, shard))))
                {
                    Fail($"m6c: shard {shard} differs from the changed file after the reconcile");
                }
            }
            Counts(conn, "m6c");
            RunQueries(conn, "m6c", visited.Where(v => v.Query == "neighbours").Take(10));
            Console.WriteLine($"  m6c: {changed.Count} changed shards detected and reconciled");
        }

        public bool Run()
        {
            var sw = Stopwatch.StartNew();
            string work = Path.Combine(tmpRoot, $"check-sql-cs-{Environment.ProcessId}-{Path.GetFileName(dataset)}");
            Directory.CreateDirectory(work);
            try
            {
                using var probe = new SqliteConnection("Data Source=:memory:");
                probe.Open();
                using (var v = probe.CreateCommand())
                {
                    v.CommandText = "select sqlite_version()";
                    Console.WriteLine($"{Path.GetFileName(dataset)}: sqlite {v.ExecuteScalar()}");
                }
                string dbPath = Path.Combine(work, "db.sqlite");
                using (var mem = Build(":memory:", dataset))
                {
                    using (var file = Build(dbPath, dataset))
                    {
                        Console.WriteLine("  built :memory: and file database");
                        foreach (var (conn, label) in new[] { (mem, "memory"), (file, "file") })
                        {
                            Counts(conn, label);
                            RunQueries(conn, label, visited);
                        }
                        Console.WriteLine($"  queries: {visited.Count} visited counts checked in both databases");
                        SelectAll(file);
                    }
                    M6w(mem);
                }
                SqliteConnection.ClearAllPools();
                M6c(dbPath, work);
                SqliteConnection.ClearAllPools();
            }
            finally
            {
                Directory.Delete(work, true);
            }
            Console.WriteLine($"  {(errors.Count == 0 ? "ok" : $"{errors.Count} errors")} ({sw.Elapsed.TotalSeconds:F1} s)");
            return errors.Count == 0;
        }
    }
}
