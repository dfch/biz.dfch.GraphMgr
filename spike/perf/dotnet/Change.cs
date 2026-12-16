// M3 (single write) and M4 (change detection) of the C# spike (FEAT feat-1-spike-cs REQ-005, REQ-006, REQ-009,
// Tasks 130.110, 130.120; spike/perf/README.md sections 6.4, 6.5, 9.2 to 9.5, 10, 12.2, 13).
using System.IO.Hashing;
using System.Text.Json;
using Microsoft.Win32.SafeHandles;

internal static class ChangeMeasurements
{
    private const int StatSweeps = 1000;
    private const int MedianHashes = 100;
    private const int HashChunk = 1 << 20;

    /// <summary>M3 in <c>st</c> (README 10): series <c>fsync</c> false on <c>data_dir</c> with
    /// <c>m3-nofsync.jsonl</c>, then the store is released and series <c>fsync</c> true runs on
    /// <c>&lt;work_dir&gt;/data-fsync/</c> (the launcher's second run copy, README 9.5) after a fresh untimed setup
    /// load, with <c>m3-fsync.jsonl</c>. Ready after the first setup load. Run 1 first checks byte identity on
    /// <c>samples/byte-identity.txt</c>. Every entry: <c>old</c> check (untimed), the timed write, the
    /// first-10-shards check (untimed). Records <c>write_*</c> per <c>fsync</c> × <c>kind</c>.</summary>
    public static void M3(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant != "st" || job.Lib != "none" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M3 runs in st/none without a process-level series, got " +
                                           $"{job.Variant}/{job.Lib}/{job.Series}");
        }
        string fsyncDir = Path.Combine(job.WorkDir, "data-fsync");
        if (!Directory.Exists(Path.Combine(fsyncDir, "nodes")) || !Directory.Exists(Path.Combine(fsyncDir, "edges")))
        {
            throw new CheckFailedException($"M3: {fsyncDir} is missing (the launcher creates it, README 9.5)");
        }
        List<WriteEntry> nofsync = WriteEntry.ReadList(job.DatasetDir, "m3-nofsync");
        List<WriteEntry> fsync = WriteEntry.ReadList(job.DatasetDir, "m3-fsync");

        // Series fsync = false on data_dir.
        Store store = SetupLoad(job.DataDir, job);
        ctx.SignalReady();
        CountCheck.Run(store, job.DatasetDir);
        if (job.Run == 1)
        {
            // README 9.4: once per serializer, in the M3 job of run 1, before any write.
            List<string> sample = ByteIdentity.SampleList(job.DatasetDir);
            long bytes = ByteIdentity.Check(store, job.DataDir, sample);
            Console.Error.WriteLine($"M3 byte identity: {sample.Count} sample shards, {bytes} bytes byte-identical");
        }
        var results = new List<(bool Fsync, string Kind, List<double> Ms)>();
        results.AddRange(WriteSeries(store, job.DataDir, job.DatasetDir, "m3-nofsync", nofsync, fsync: false));

        // Release the store of the first series before the fresh setup load (memory at s12m), untimed.
        store = null!;
        GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: true);
        GC.WaitForPendingFinalizers();

        // Series fsync = true on the second run copy.
        store = SetupLoad(fsyncDir, job);
        CountCheck.Run(store, job.DatasetDir);
        results.AddRange(WriteSeries(store, fsyncDir, job.DatasetDir, "m3-fsync", fsync, fsync: true));

        foreach (var (isFsync, kind, ms) in results)
        {
            ctx.Records.Latency("write", ms, new InProcessSeries(Fsync: isFsync, Kind: kind));
        }
    }

    /// <summary>A setup load (README 10): the <c>st</c> procedure, not timed for the measurement.</summary>
    private static Store SetupLoad(string dataDir, Job job) => Store.Load(dataDir, job.ShardChars, null, out _);

    /// <summary>Applies one write list to one run copy; returns the durations per <c>kind</c> (node first).</summary>
    private static (bool, string, List<double>)[] WriteSeries(
        Store store, string dataDir, string datasetDir, string list, List<WriteEntry> entries, bool fsync)
    {
        var node = new List<double>(entries.Count);
        var edge = new List<double>(entries.Count);
        var check = new WriteCheck(datasetDir, dataDir, list);
        using (var writer = new ShardWriter(store, dataDir, datasetDir, fsync))
        {
            foreach (WriteEntry entry in entries)
            {
                var (entity, shard) = writer.Check(entry, list);
                long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
                writer.Apply(entity, shard, entry);
                long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
                (entry.Kind == EntityKind.Node ? node : edge).Add(Clock.Ms(t0, t1));
                check.AfterWrite(entry);
            }
        }
        Console.Error.WriteLine($"M3 write check {list}: first {check.Shards} shards written, {check.Writes} writes " +
                                $"equal the expected bytes; {entries.Count} old checks passed");
        return [(fsync, "node", node), (fsync, "edge", edge)];
    }

    /// <summary>M4 (README 10): part (s) in <c>st</c> without a series (warm by definition: the launcher pre-reads),
    /// part (h) in <c>par</c> with cache <c>cold</c> or <c>warm</c>. No load: ready after the known shard file
    /// list of <c>data_dir</c> is taken, before the measured operations.</summary>
    public static void M4(BenchContext ctx)
    {
        Job job = ctx.Job;
        bool partS = job.Variant == "st" && job.Series.Cache is null;
        bool partH = job.Variant == "par" && job.Series.Cache is ("cold" or "warm");
        if (!(partS || partH) || job.Lib != "none" || job.Series.Changes is not null)
        {
            throw new CheckFailedException(
                $"M4 runs as part (s) in st without series or part (h) in par with cache cold or warm, got " +
                $"{job.Variant}/{job.Lib}/{job.Series}");
        }
        // The known shard file list (README 4.6), taken once; paths encoded once for stat.
        string[] paths = [.. Store.ListShards(job.DataDir, job.ShardChars)
            .Select(s => Path.Combine(job.DataDir, Store.RelativePath(s.Kind, s.Prefix)))];
        if (partS)
        {
            StatAndHashOne(ctx, paths);
        }
        else
        {
            HashSweep(ctx, paths);
        }
    }

    /// <summary>M4 (s): 1 000 stat sweeps (<c>st_size</c>, exact <c>st_mtime_ns</c> through glibc <c>stat</c>,
    /// kept per file), then 100 XXH3-64 hashes (read and hash) of the median shard: all shard files sorted by size,
    /// then path, index <c>floor(n/2)</c>.</summary>
    private static void StatAndHashOne(BenchContext ctx, string[] paths)
    {
        Posix.CheckPlatform();
        byte[][] native = [.. paths.Select(Posix.Utf8Z)];
        var stats = new FileStat[paths.Length];
        var sweepMs = new List<double>(StatSweeps);
        ctx.SignalReady();

        for (int sweep = 0; sweep < StatSweeps; sweep++)
        {
            long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
            for (int i = 0; i < native.Length; i++)
            {
                stats[i] = Posix.Stat(native[i]);
            }
            long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
            sweepMs.Add(Clock.Ms(t0, t1));
        }

        int[] order = [.. Enumerable.Range(0, paths.Length)
            .OrderBy(i => stats[i].Size)
            .ThenBy(i => paths[i], StringComparer.Ordinal)];
        string median = paths[order[paths.Length / 2]];
        var hashMs = new List<double>(MedianHashes);
        var hasher = new XxHash3();
        byte[] buffer = new byte[HashChunk];
        ulong first = 0;
        for (int n = 0; n < MedianHashes; n++)
        {
            long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
            ulong hash = HashFile(median, hasher, buffer, out _);
            long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
            hashMs.Add(Clock.Ms(t0, t1));
            if (n == 0)
            {
                first = hash;
            }
            else if (hash != first)
            {
                throw new CheckFailedException($"M4: hash of {median} changed between reads");
            }
        }

        CheckStat(paths, stats);
        Console.Error.WriteLine($"M4 (s): {paths.Length} shard files, median shard {median} " +
                                $"({stats[order[paths.Length / 2]].Size} bytes, xxh3 {first:x16})");
        RecordWriter records = ctx.Records;
        records.Latency("stat_sweep", sweepMs);
        records.Latency("hash_one", hashMs);
        records.Count("shard_files", paths.Length);
    }

    /// <summary>Untimed: the P/Invoke <c>stat</c> agrees with .NET (size exactly, mtime to its 100 ns
    /// resolution), so the struct layout is right.</summary>
    private static void CheckStat(string[] paths, FileStat[] stats)
    {
        for (int i = 0; i < paths.Length; i++)
        {
            var info = new FileInfo(paths[i]);
            long ticks = (info.LastWriteTimeUtc - DateTime.UnixEpoch).Ticks;
            if (stats[i].Size != info.Length || stats[i].MtimeNs / 100 != ticks)
            {
                throw new CheckFailedException(
                    $"M4: stat of {paths[i]}: size {stats[i].Size}, mtime_ns {stats[i].MtimeNs}; .NET says " +
                    $"size {info.Length}, ticks since epoch {ticks}");
            }
        }
    }

    /// <summary>M4 (h): one XXH3-64 hash sweep (read and hash) over all shard files with exactly <c>P</c> workers
    /// (REQ-002). Metrics <c>hash_sweep</c> and <c>hash_bytes</c>; untimed, <c>hash_bytes</c> must equal
    /// <c>node_bytes + edge_bytes</c> of <c>expected/counts.json</c>.</summary>
    private static void HashSweep(BenchContext ctx, string[] paths)
    {
        Job job = ctx.Job;
        var hashes = new ulong[paths.Length];
        long total = 0;
        ctx.SignalReady();

        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
        Parallel.For(0, paths.Length, job.ParallelOptions,
            () => (Hasher: new XxHash3(), Buffer: new byte[HashChunk], Bytes: 0L),
            (i, _, local) =>
            {
                hashes[i] = HashFile(paths[i], local.Hasher, local.Buffer, out long bytes);
                local.Bytes += bytes;
                return local;
            },
            local => Interlocked.Add(ref total, local.Bytes));
        long t1 = System.Diagnostics.Stopwatch.GetTimestamp();

        using var doc = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(job.DatasetDir, "expected", "counts.json")));
        long expected = doc.RootElement.GetProperty("node_bytes").GetInt64() +
                        doc.RootElement.GetProperty("edge_bytes").GetInt64();
        if (total != expected)
        {
            throw new CheckFailedException($"M4: hash_bytes {total} != node_bytes + edge_bytes {expected}");
        }
        Console.Error.WriteLine($"M4 (h): {paths.Length} shard files, {total} bytes hashed with {job.Parallelism} " +
                                $"workers");
        ctx.Records.Ms("hash_sweep", Clock.Ms(t0, t1));
        ctx.Records.Bytes("hash_bytes", total);
        GC.KeepAlive(hashes);
    }

    /// <summary>Reads a file to the end in chunks and returns its XXH3-64 hash (seed 0).</summary>
    private static ulong HashFile(string path, XxHash3 hasher, byte[] buffer, out long bytes)
    {
        hasher.Reset();
        bytes = 0;
        using SafeFileHandle handle = File.OpenHandle(path, FileMode.Open, FileAccess.Read, FileShare.Read);
        int n;
        while ((n = RandomAccess.Read(handle, buffer, bytes)) > 0)
        {
            hasher.Append(buffer.AsSpan(0, n));
            bytes += n;
        }
        return hasher.GetCurrentHashAsUInt64();
    }
}
