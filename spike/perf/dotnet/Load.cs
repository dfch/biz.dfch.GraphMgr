// M1 (load, cold and warm) and M2 (memory after load, in the M1 warm job) of the C# spike (FEAT feat-1-spike-cs
// REQ-003, Tasks 110.110, 110.120; spike/perf/README.md sections 10, 12.2, 13), and the entity-count check after
// every load (REQ-009, Task 110.140; README 6.6, 9.4).
using System.Globalization;
using System.Text.Json;

internal static class LoadMeasurements
{
    /// <summary>M1 in the variants <c>st</c> (one thread), <c>par</c> and <c>par-sgc</c> (<c>P</c> workers over
    /// shards). Ready after the index phase. The warm job also writes the M2 records.</summary>
    public static void M1(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant is not ("st" or "par" or "par-sgc"))
        {
            throw new CheckFailedException($"M1 has no variant {job.Variant}");
        }
        if (job.Series.Cache is not ("cold" or "warm"))
        {
            throw new CheckFailedException($"M1 needs cache cold or warm, got {job.Series.Cache ?? "null"}");
        }

        Store store = Store.Load(job.DataDir, job.ShardChars, job.IsParallel ? job.ParallelOptions : null,
            out LoadTiming timing);
        ReadyPoint ready = ctx.SignalReady();

        // Correctness (README 9.4), outside every timed region; a failure is the job's failed record (exit 3).
        CountCheck.Run(store, job.DatasetDir);

        RecordWriter records = ctx.Records;
        records.Ms("t1", ready.T1Ms);
        records.Ms("parse_phase", Clock.Ms(timing.OpenNs, timing.ParsedNs));
        records.Ms("index_phase", Clock.Ms(timing.ParsedNs, timing.IndexedNs));
        records.Ms("load_phase", Clock.Ms(timing.OpenNs, ready.TReadyNs));
        records.Count("entities", store.EntityCount);

        if (job.Series.Cache == "warm")
        {
            // M2 (README 10): after ready, a full blocking compacting GC, then VmRSS and the managed heap.
            GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: true);
            long rss = ProcStatus.VmRssBytes();
            long heap = GC.GetGCMemoryInfo().HeapSizeBytes;
            records.Bytes("rss", rss, measurement: "M2");
            records.Bytes("managed_heap", heap, measurement: "M2");
        }
        // The store is the measured object: keep it reachable until M2 is read.
        GC.KeepAlive(store);
    }
}

/// <summary>Durations from <c>Stopwatch.GetTimestamp()</c> reads (ns, README 9.3).</summary>
internal static class Clock
{
    public static double Ms(long fromNs, long toNs) => (toNs - fromNs) / 1e6;
}

/// <summary>Values of <c>/proc/self/status</c>.</summary>
internal static class ProcStatus
{
    /// <summary><c>VmRSS</c> in bytes (README 10 M2, M6).</summary>
    public static long VmRssBytes()
    {
        foreach (string line in File.ReadLines("/proc/self/status"))
        {
            if (line.StartsWith("VmRSS:", StringComparison.Ordinal))
            {
                string[] parts = line.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length == 3 && parts[2] == "kB")
                {
                    return long.Parse(parts[1], NumberStyles.None, CultureInfo.InvariantCulture) * 1024;
                }
                break;
            }
        }
        throw new InvalidOperationException("no VmRSS line in kB in /proc/self/status");
    }
}

/// <summary>Entity counts after a load equal <c>expected/counts.json</c> (README 6.6: <c>nodes</c>, <c>edges</c>,
/// <c>node_types</c>, <c>edge_types</c>).</summary>
internal static class CountCheck
{
    /// <exception cref="CheckFailedException">A count differs (metric <c>run</c>, reason <c>count check: ...</c>).</exception>
    public static void Run(Store store, string datasetDir)
    {
        using var doc = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(datasetDir, "expected", "counts.json")));
        JsonElement expected = doc.RootElement;
        var problems = new List<string>();
        Compare(problems, "nodes", expected.GetProperty("nodes").GetInt64(), store.NodeCount);
        Compare(problems, "edges", expected.GetProperty("edges").GetInt64(), store.EdgeCount);
        CompareTypes(problems, "node_types", expected.GetProperty("node_types"), store, EntityKind.Node);
        CompareTypes(problems, "edge_types", expected.GetProperty("edge_types"), store, EntityKind.Edge);
        if (problems.Count > 0)
        {
            throw new CheckFailedException($"count check: {string.Join("; ", problems)}");
        }
    }

    private static void Compare(List<string> problems, string what, long expected, long actual)
    {
        if (expected != actual)
        {
            problems.Add($"{what} {actual} != expected {expected}");
        }
    }

    private static void CompareTypes(List<string> problems, string what, JsonElement expected, Store store,
        EntityKind kind)
    {
        var actual = store.ByType
            .Where(t => t.Value.Count > 0 && t.Value.First().Kind == kind)
            .ToDictionary(t => t.Key, t => (long)t.Value.Count, StringComparer.Ordinal);
        foreach (JsonProperty p in expected.EnumerateObject())
        {
            Compare(problems, $"{what}.{p.Name}", p.Value.GetInt64(), actual.GetValueOrDefault(p.Name));
            actual.Remove(p.Name);
        }
        foreach (var (type, count) in actual)
        {
            problems.Add($"{what}.{type} {count} != expected 0");
        }
    }
}
