// M4b (reload one shard) and M4c (watcher latency) of the C# spike (FEAT feat-1-spike-cs REQ-009, REQ-011,
// Task 145.100; spike/perf/README.md sections 6.4, 9.4, 9.5, 10, 12.2, 13).
//
// M4b: setup load from the run copy; for each entry of writes/m4b.jsonl: the "old" check against the store and the
// change applied to the shard file (README 6.4 byte replacement, temporary file and rename), both untimed; timed:
// Store.ReloadShard (read and parse the shard, remove its old entities and their adjacency from all indexes, insert
// the new ones).
// M4c (lib fsw): setup load from the run copy; one FileSystemWatcher each on data_dir/nodes and data_dir/edges
// (non-recursive, InternalBufferSize set explicitly to WatcherBufferSize); for each entry of writes/m4c.jsonl: the
// "old" check, then the write as in M3 without fsync (set updated, serialize the shard to <shard>.tmp, t_w, rename).
// The first watcher event whose path (Created, Changed, Deleted) or destination path (Renamed: FullPath) is the shard
// file triggers the M4b reload of that shard inside the event handler; Created and Changed events of <shard>.tmp and
// every other event do not count. notify = event - t_w, notify_reload = end of the reload - t_w. The writer waits
// 20 ms after the reload before the next entry. The first 10 shards written are checked against the expected bytes.
using System.Diagnostics;

internal static class ReactionMeasurements
{
    /// <summary>The <c>FileSystemWatcher.InternalBufferSize</c> of M4c (REQ-011: set explicitly, recorded in
    /// RESULTS.md): 64 KiB, the documented maximum, instead of the default 8 KiB.</summary>
    public const int WatcherBufferSize = 64 * 1024;

    /// <summary>README 10 M4c: wait after the reload before the next entry.</summary>
    private const int PauseMs = 20;

    /// <summary>A watcher event that does not arrive within this time is a failure.</summary>
    private static readonly TimeSpan EventTimeout = TimeSpan.FromSeconds(10);

    /// <summary>M4b in <c>st</c> (README 10): records <c>reload_*</c>.</summary>
    public static void M4b(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant != "st" || job.Lib != "none" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M4b runs in st/none without a process-level series, got " +
                                           $"{job.Variant}/{job.Lib}/{job.Series}");
        }
        List<WriteEntry> entries = WriteEntry.ReadList(job.DatasetDir, "m4b");

        Store store = Store.Load(job.DataDir, job.ShardChars, parallel: null, out _);
        ctx.SignalReady();
        CountCheck.Run(store, job.DatasetDir);

        var reloadMs = new List<double>(entries.Count);
        using (var writer = new ShardWriter(store, job.DataDir, job.DatasetDir, fsync: false))
        {
            foreach (WriteEntry entry in entries)
            {
                // Untimed: the old check, then the change applied to the shard file (README 6.4).
                var (_, shard) = writer.Check(entry, "m4b");
                ApplyToFile(writer, entry);

                long t0 = Stopwatch.GetTimestamp();
                store.ReloadShard(job.DataDir, shard);
                long t1 = Stopwatch.GetTimestamp();
                reloadMs.Add(Clock.Ms(t0, t1));

                CheckReloaded(store, entry, "m4b");
            }
        }
        CountCheck.Run(store, job.DatasetDir);
        Console.Error.WriteLine($"M4b: {entries.Count} old checks passed, {entries.Count} shards reloaded with the " +
                                "new updated value; counts equal expected/counts.json after the last reload");
        ctx.Records.Latency("reload", reloadMs);
    }

    /// <summary>M4c in <c>st</c> with <c>lib</c> <c>fsw</c> (README 10): records <c>notify_*</c> and
    /// <c>notify_reload_*</c>.</summary>
    public static void M4c(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant != "st" || job.Lib != "fsw" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M4c runs in st/fsw without a process-level series, got " +
                                           $"{job.Variant}/{job.Lib}/{job.Series}");
        }
        List<WriteEntry> entries = WriteEntry.ReadList(job.DatasetDir, "m4c");

        Store store = Store.Load(job.DataDir, job.ShardChars, parallel: null, out _);
        ctx.SignalReady();
        CountCheck.Run(store, job.DatasetDir);

        var notifyMs = new List<double>(entries.Count);
        var reloadMs = new List<double>(entries.Count);
        var check = new WriteCheck(job.DatasetDir, job.DataDir, "m4c");
        ShardWatcher.Stats stats;
        using (var writer = new ShardWriter(store, job.DataDir, job.DatasetDir, fsync: false))
        using (var watcher = new ShardWatcher(store, job.DataDir, WatcherBufferSize))
        {
            foreach (WriteEntry entry in entries)
            {
                var (entity, shard) = writer.Check(entry, "m4c");
                // The write as in M3 without fsync; t_w immediately before the rename.
                entity.Updated = entry.New;
                writer.WriteTemp(shard);
                watcher.Expect(shard);
                long tw = Stopwatch.GetTimestamp();
                writer.Replace(shard.RelativePath);
                var (eventNs, reloadedNs) = watcher.Wait(EventTimeout);
                notifyMs.Add(Clock.Ms(tw, eventNs));
                reloadMs.Add(Clock.Ms(tw, reloadedNs));

                // Untimed, during the pause before the next entry.
                long pauseFrom = Stopwatch.GetTimestamp();
                check.AfterWrite(entry);
                CheckReloaded(store, entry, "m4c");
                int left = PauseMs - (int)(Stopwatch.GetElapsedTime(pauseFrom).TotalMilliseconds);
                Thread.Sleep(Math.Max(left, 0));
            }
            stats = watcher.Statistics;
        }
        CountCheck.Run(store, job.DatasetDir);
        Console.Error.WriteLine(
            $"M4c watcher: InternalBufferSize {WatcherBufferSize}; matched events {stats.Matched} " +
            $"({string.Join(", ", stats.MatchedByType.Select(t => $"{t.Key} {t.Value}"))}); ignored events " +
            $"{stats.Ignored} (on .tmp files {stats.IgnoredTemp}, on shard files {stats.IgnoredShard}); " +
            $"Error events {stats.Errors}");
        Console.Error.WriteLine($"M4c write check m4c: first {check.Shards} shards written, {check.Writes} writes " +
                                $"equal the expected bytes; {entries.Count} old checks passed; every write reloaded");
        ctx.Records.Latency("notify", notifyMs);
        ctx.Records.Latency("notify_reload", reloadMs);
    }

    /// <summary>README 6.4: the change applied to the shard file in <c>data_dir</c> by byte replacement, temporary
    /// file and rename (M4b, untimed).</summary>
    private static void ApplyToFile(ShardWriter writer, WriteEntry entry)
    {
        byte[] content = File.ReadAllBytes(Path.Combine(writer.DataDir, entry.Shard));
        if (!WriteCheck.ReplaceUpdated(content, entry))
        {
            throw new CheckFailedException(
                $"old check: m4b seq {entry.Seq}: {entry.Shard} has no line of {entry.IdText} with " +
                $"\"updated\":\"{entry.OldText}\"");
        }
        writer.WriteTemp(entry.Shard, content);
        writer.Replace(entry.Shard);
    }

    /// <summary>Untimed: after the reload, the store holds the entity of the entry with the new value.</summary>
    private static void CheckReloaded(Store store, WriteEntry entry, string list)
    {
        ReadOnlySpan<byte> expected = entry.New;
        if (!store.ById.TryGetValue(entry.Id, out Entity? e) || e.Kind != entry.Kind ||
            !((ReadOnlySpan<byte>)e.Updated).SequenceEqual(expected))
        {
            throw new CheckFailedException(
                $"reload check: {list} seq {entry.Seq}: {entry.KindName} {entry.IdText} does not have updated " +
                $"{entry.NewText} after the reload of {entry.Shard}");
        }
    }
}

/// <summary>Two <see cref="FileSystemWatcher"/>s on <c>data_dir/nodes</c> and <c>data_dir/edges</c> that reload a
/// shard into the store when the event of its expected write arrives (README 10 M4c).</summary>
internal sealed class ShardWatcher : IDisposable
{
    private readonly Store store;
    private readonly string dataDir;
    private readonly FileSystemWatcher[] watchers;
    private readonly ManualResetEventSlim done = new(false);
    private readonly object gate = new();
    private readonly Dictionary<string, int> matchedByType = new(StringComparer.Ordinal);
    private Shard? pending;
    private string? pendingPath;
    private long eventNs;
    private long reloadedNs;
    private Exception? failure;
    private int ignored;
    private int ignoredTemp;
    private int ignoredShard;
    private int errors;

    public ShardWatcher(Store store, string dataDir, int bufferSize)
    {
        this.store = store;
        this.dataDir = Path.GetFullPath(dataDir);
        watchers = [.. new[] { "nodes", "edges" }.Select(sub => Create(Path.Combine(this.dataDir, sub), bufferSize))];
    }

    /// <summary>Event counts (REQ-011: buffer overflows are <c>Error</c> events).</summary>
    internal sealed record Stats(
        int Matched, IReadOnlyDictionary<string, int> MatchedByType, int Ignored, int IgnoredTemp, int IgnoredShard,
        int Errors);

    public Stats Statistics
    {
        get
        {
            lock (gate)
            {
                return new Stats(matchedByType.Values.Sum(), new Dictionary<string, int>(matchedByType), ignored,
                    ignoredTemp, ignoredShard, errors);
            }
        }
    }

    /// <summary>Announces the write of <paramref name="shard"/>; call before <c>t_w</c> and the rename.</summary>
    public void Expect(Shard shard)
    {
        lock (gate)
        {
            done.Reset();
            failure = null;
            pendingPath = Path.Combine(dataDir, shard.RelativePath);
            pending = shard;
        }
    }

    /// <summary>Waits for the reload triggered by the expected event.</summary>
    /// <returns>The clock reads of the event and of the end of the reload.</returns>
    /// <exception cref="CheckFailedException">No event in time, or the reload failed.</exception>
    public (long EventNs, long ReloadedNs) Wait(TimeSpan timeout)
    {
        if (!done.Wait(timeout))
        {
            string? path;
            lock (gate)
            {
                path = pendingPath;
                pending = null;
            }
            throw new CheckFailedException($"watcher: no event for {path} within {timeout.TotalSeconds} s " +
                                           $"(Error events so far: {Volatile.Read(ref errors)})");
        }
        if (failure is Exception e)
        {
            throw e is CheckFailedException ? e : new CheckFailedException($"watcher reload: {e.Message}");
        }
        return (eventNs, reloadedNs);
    }

    public void Dispose()
    {
        foreach (FileSystemWatcher w in watchers)
        {
            w.EnableRaisingEvents = false;
            w.Dispose();
        }
        done.Dispose();
    }

    private FileSystemWatcher Create(string dir, int bufferSize)
    {
        var w = new FileSystemWatcher(dir)
        {
            IncludeSubdirectories = false,
            InternalBufferSize = bufferSize,
            NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite | NotifyFilters.Size,
        };
        w.Created += (_, e) => OnEvent(e.FullPath, "Created");
        w.Changed += (_, e) => OnEvent(e.FullPath, "Changed");
        w.Deleted += (_, e) => OnEvent(e.FullPath, "Deleted");
        // Renamed: FullPath is the destination path (the shard), OldFullPath the source (<shard>.tmp).
        w.Renamed += (_, e) => OnEvent(e.FullPath, "Renamed");
        w.Error += (_, e) =>
        {
            Interlocked.Increment(ref errors);
            Console.Error.WriteLine($"M4c watcher Error event on {dir}: {e.GetException().GetType().Name}: " +
                                    e.GetException().Message);
        };
        if (w.InternalBufferSize != bufferSize)
        {
            throw new InvalidOperationException($"InternalBufferSize {w.InternalBufferSize} != {bufferSize}");
        }
        w.EnableRaisingEvents = true;
        return w;
    }

    /// <summary>The matching rule (REQ-011): the first event whose path is the expected shard file triggers the
    /// reload, in this handler; every other event is counted and ignored.</summary>
    private void OnEvent(string path, string type)
    {
        long now = Stopwatch.GetTimestamp();
        Shard? shard;
        lock (gate)
        {
            if (pending is null || !string.Equals(path, pendingPath, StringComparison.Ordinal))
            {
                ignored++;
                if (path.EndsWith(".tmp", StringComparison.Ordinal))
                {
                    ignoredTemp++;
                }
                else
                {
                    ignoredShard++;
                }
                return;
            }
            shard = pending;
            pending = null;
            matchedByType[type] = matchedByType.GetValueOrDefault(type) + 1;
        }
        eventNs = now;
        try
        {
            store.ReloadShard(dataDir, shard);
        }
        catch (Exception e)
        {
            failure = e;
        }
        reloadedNs = Stopwatch.GetTimestamp();
        done.Set();
    }
}
