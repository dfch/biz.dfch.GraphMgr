// M5 (traversal in memory) of the C# spike and the query protocol shared with M6 (FEAT feat-1-spike-cs REQ-007,
// REQ-009, Tasks 140.100, 140.120; spike/perf/README.md sections 6.3, 6.6, 9.4, 10, 12.2, 13).
//
// Queries (README 10 M5): each returns the set of distinct visited node ids, start excluded; visited = set size.
// neighbours: distance 1 over all edge types, both directions. hop2, hop3: distance 1 to 2 or 1 to 3 over from, to and
// cc edges only, ignoring direction (breadth-first by levels, every node expanded at most once).
// Protocol (M5 and M6): per query, one untimed pass over the start list, then one timed pass, every start id timed on
// its own; after each pass, outside the timed region, every visited count is compared with expected/visited.jsonl.
using System.Text.Json;

/// <summary>Start list and expected visited counts of one query (README 6.3, 6.6).</summary>
internal sealed class QueryWorkload
{
    /// <summary>The queries in the order of <c>expected/visited.jsonl</c> and of the records.</summary>
    public static readonly string[] Names = ["neighbours", "hop2", "hop3"];

    private QueryWorkload(string name, string[] startIds, long[] expected)
    {
        Name = name;
        StartIds = startIds;
        Expected = expected;
    }

    public string Name { get; }

    /// <summary>The start ids of <c>start/&lt;query&gt;.txt</c> in list order.</summary>
    public string[] StartIds { get; }

    /// <summary>The visited count of every start id (same index), from <c>expected/visited.jsonl</c>.</summary>
    public long[] Expected { get; }

    /// <summary>Reads the three start lists and <c>expected/visited.jsonl</c>; the expected lines must list the start
    /// ids of each query in start-list order (README 6.6).</summary>
    /// <exception cref="CheckFailedException">The files do not agree.</exception>
    public static QueryWorkload[] Load(string datasetDir)
    {
        var expected = Names.ToDictionary(q => q, _ => new List<(string Start, long Visited)>(), StringComparer.Ordinal);
        foreach (string line in File.ReadLines(Path.Combine(datasetDir, "expected", "visited.jsonl")))
        {
            if (line.Length == 0)
            {
                continue;
            }
            using var doc = JsonDocument.Parse(line);
            JsonElement e = doc.RootElement;
            string query = e.GetProperty("query").GetString()!;
            if (!expected.TryGetValue(query, out var list))
            {
                throw new CheckFailedException($"visited check: expected/visited.jsonl has unknown query {query}");
            }
            list.Add((e.GetProperty("start_id").GetString()!, e.GetProperty("visited").GetInt64()));
        }
        return [.. Names.Select(q =>
        {
            string[] starts = [.. File.ReadLines(Path.Combine(datasetDir, "start", $"{q}.txt")).Where(l => l.Length > 0)];
            var exp = expected[q];
            if (!exp.Select(x => x.Start).SequenceEqual(starts, StringComparer.Ordinal))
            {
                throw new CheckFailedException(
                    $"visited check: expected/visited.jsonl {q} ({exp.Count} lines) does not list start/{q}.txt " +
                    $"({starts.Length} ids) in order");
            }
            return new QueryWorkload(q, starts, [.. exp.Select(x => x.Visited)]);
        })];
    }
}

/// <summary>The M5 protocol (README 10), used by M5 and M6, with the visited check of README 9.4.</summary>
internal static class QueryProtocol
{
    /// <summary>The timed pass of one query.</summary>
    /// <param name="DurationsMs">One duration per start id.</param>
    /// <param name="VisitedSum">Sum of the visited counts of the timed pass (README 12.2 <c>visited_sum</c>).</param>
    internal sealed record Result(string Query, List<double> DurationsMs, long VisitedSum);

    /// <summary>Runs every query: an untimed pass over its start list, then a timed pass. After each pass (outside
    /// the timed region) every visited count is checked against the expected count.</summary>
    /// <param name="visit">Runs query <c>q</c> (index into <see cref="QueryWorkload.Names"/>) for start index
    /// <c>i</c> and returns the visited count; the whole call is the timed operation.</param>
    /// <exception cref="CheckFailedException">A visited count differs (reason <c>visited check: ...</c>).</exception>
    public static List<Result> Run(string measurement, QueryWorkload[] workloads, Func<int, int, int> visit)
    {
        var results = new List<Result>(workloads.Length);
        for (int q = 0; q < workloads.Length; q++)
        {
            QueryWorkload w = workloads[q];
            int n = w.StartIds.Length;
            var visited = new int[n];

            // Untimed pass.
            for (int i = 0; i < n; i++)
            {
                visited[i] = visit(q, i);
            }
            Check(measurement, w, visited, "untimed");

            // Timed pass: one clock read before and after each query.
            var durations = new List<double>(n);
            for (int i = 0; i < n; i++)
            {
                long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
                int count = visit(q, i);
                long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
                durations.Add(Clock.Ms(t0, t1));
                visited[i] = count;
            }
            Check(measurement, w, visited, "timed");
            results.Add(new Result(w.Name, durations, visited.Sum(v => (long)v)));
        }
        Console.Error.WriteLine(
            $"{measurement} visited check: " +
            string.Join(", ", workloads.Select(w => $"{w.Name} {w.StartIds.Length}")) +
            $" start ids; untimed and timed pass equal expected/visited.jsonl " +
            $"({2 * workloads.Sum(w => w.StartIds.Length)} counts)");
        return results;
    }

    /// <summary>Writes <c>query_*</c> and <c>visited_sum</c> per <c>query</c> (README 12.2).</summary>
    public static void Write(RecordWriter records, List<Result> results)
    {
        foreach (Result r in results)
        {
            var series = new InProcessSeries(Query: r.Query);
            records.Latency("query", r.DurationsMs, series);
            records.Count("visited_sum", r.VisitedSum, series);
        }
    }

    private static void Check(string measurement, QueryWorkload w, int[] visited, string pass)
    {
        for (int i = 0; i < visited.Length; i++)
        {
            if (visited[i] != w.Expected[i])
            {
                throw new CheckFailedException(
                    $"visited check: {measurement} {w.Name} {w.StartIds[i]}: visited {visited[i]} != expected " +
                    $"{w.Expected[i]} ({pass} pass)");
            }
        }
    }
}

/// <summary>The M5 queries on the in-memory store (README 10).</summary>
internal static class Traversal
{
    // Type strings are interned (EntityTypes.Intern), so the hop filter compares references.
    private static readonly string From = string.Intern("from");
    private static readonly string To = string.Intern("to");
    private static readonly string Cc = string.Intern("cc");

    /// <summary><c>neighbours</c>: distinct nodes at distance 1 over all edge types, both directions, start excluded.</summary>
    public static HashSet<Guid> Neighbours(Store store, Guid start)
    {
        var node = (Node)store.ById[start];
        var visited = new HashSet<Guid>(node.Out.Count + node.In.Count);
        foreach (Edge e in node.Out.AsSpan())
        {
            visited.Add(e.Dst);
        }
        foreach (Edge e in node.In.AsSpan())
        {
            visited.Add(e.Src);
        }
        visited.Remove(start);
        return visited;
    }

    /// <summary><c>hop2</c> (<paramref name="depth"/> 2), <c>hop3</c> (3): distinct nodes at distance 1 to
    /// <paramref name="depth"/> over <c>from</c>, <c>to</c> and <c>cc</c> edges, ignoring direction, start excluded.</summary>
    public static HashSet<Guid> Hops(Store store, Guid start, int depth)
    {
        var visited = new HashSet<Guid> { start };
        var frontier = new List<Node> { (Node)store.ById[start] };
        var next = new List<Node>();
        for (int d = 1; d <= depth && frontier.Count > 0; d++)
        {
            // The nodes of the last level are not expanded, so they need no lookup.
            bool expand = d < depth;
            foreach (Node node in frontier)
            {
                foreach (Edge e in node.Out.AsSpan())
                {
                    if (IsPersonEdge(e) && visited.Add(e.Dst) && expand)
                    {
                        next.Add((Node)store.ById[e.Dst]);
                    }
                }
                foreach (Edge e in node.In.AsSpan())
                {
                    if (IsPersonEdge(e) && visited.Add(e.Src) && expand)
                    {
                        next.Add((Node)store.ById[e.Src]);
                    }
                }
            }
            (frontier, next) = (next, frontier);
            next.Clear();
        }
        visited.Remove(start);
        return visited;
    }

    private static bool IsPersonEdge(Edge e) =>
        ReferenceEquals(e.Type, From) || ReferenceEquals(e.Type, To) || ReferenceEquals(e.Type, Cc);
}

internal static class TraversalMeasurements
{
    /// <summary>M5 in <c>st</c> (README 10, 13): setup load from <c>data_dir</c>, ready, count check, then the query
    /// protocol on the start lists with the visited check. Records <c>query_*</c> and <c>visited_sum</c> per
    /// <c>query</c>.</summary>
    public static void M5(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant != "st" || job.Lib != "none" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M5 runs in st/none without a process-level series, got " +
                                           $"{job.Variant}/{job.Lib}/{job.Series}");
        }
        QueryWorkload[] workloads = QueryWorkload.Load(job.DatasetDir);

        Store store = Store.Load(job.DataDir, job.ShardChars, parallel: null, out _);
        ctx.SignalReady();
        CountCheck.Run(store, job.DatasetDir);

        // Start ids as Guid, untimed; every start id must be a node of the store.
        Guid[][] starts = [.. workloads.Select(w => w.StartIds.Select(s => StartNode(store, s)).ToArray())];
        List<QueryProtocol.Result> results = QueryProtocol.Run("M5", workloads, (q, i) => q switch
        {
            0 => Traversal.Neighbours(store, starts[q][i]).Count,
            1 => Traversal.Hops(store, starts[q][i], 2).Count,
            _ => Traversal.Hops(store, starts[q][i], 3).Count,
        });
        QueryProtocol.Write(ctx.Records, results);
    }

    private static Guid StartNode(Store store, string id) =>
        Guid.TryParseExact(id, "D", out Guid g) && store.GetNode(g) is not null
            ? g
            : throw new CheckFailedException($"visited check: start id {id} is not a node of the store");
}
