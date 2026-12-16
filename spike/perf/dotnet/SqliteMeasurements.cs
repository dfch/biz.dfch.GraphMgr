// SQLite measurements of the C# spike with Microsoft.Data.Sqlite (FEAT feat-1-spike-cs REQ-008, REQ-009,
// Tasks 140.110, 140.120; spike/perf/README.md sections 8, 9.4, 10, 12.2, 13): M6. M6d, M6w, M6c, M6c-o and
// prep-cache are in SqliteModels.cs; both use the reusable layer of Sqlite.cs.
internal static class SqliteMeasurements
{
    /// <summary>M6 in <c>sqlite-mem</c> and <c>sqlite-file</c> (README 10): setup load from <c>data_dir</c>, ready,
    /// count check; then <c>VmRSS</c> after a full GC, the timed build from the loaded store (from opening the
    /// connection to the end of index creation; <c>:memory:</c> or <c>&lt;work_dir&gt;/db.sqlite</c>), <c>VmRSS</c>
    /// after a full GC; then the M5 queries in SQL with the M5 protocol and the visited check. Records <c>build</c>,
    /// <c>rss_delta</c>, <c>file_size</c> (file only), and <c>query_*</c>, <c>visited_sum</c> per <c>query</c>; every
    /// record carries <c>params.sqlite_version</c>.</summary>
    public static void M6(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Lib != "none" || job.Series.Cache is not null || job.Series.Changes is not null)
        {
            throw new CheckFailedException($"M6 runs with lib none and without a process-level series, got " +
                                           $"{job.Lib}/{job.Series}");
        }
        string target = SqliteDb.Target(job);
        bool isFile = target != SqliteDb.Memory;
        if (isFile && SqliteDb.FileExists(target))
        {
            throw new CheckFailedException($"M6: {target} exists, the build needs a new file");
        }
        Posix.CheckPlatform();
        SqlDefinitions sql = SqlDefinitions.Load(Path.Combine(job.SpikePerfDir, "sql"));
        QueryWorkload[] workloads = QueryWorkload.Load(job.DatasetDir);

        Store store = Store.Load(job.DataDir, job.ShardChars, parallel: null, out _);
        ctx.SignalReady();
        CountCheck.Run(store, job.DatasetDir);

        // Build, with VmRSS before and after, both read after a full GC as in M2 (README 10).
        long rssBefore = RssAfterFullGc();
        long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
        SqliteDb db = SqliteBuilder.FromStore(store, job.DataDir, target, sql);
        long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
        using (db)
        {
            long rssAfter = RssAfterFullGc();
            // The store stays loaded across both reads, so the delta is the database (README 12.2 rss_delta).
            GC.KeepAlive(store);
            long? fileSize = isFile ? SqliteDb.FileSize(target) : null;
            ctx.Records.SqliteVersion = db.Version();

            List<QueryProtocol.Result> results;
            using (var queries = new SqlQueries(db))
            {
                results = QueryProtocol.Run("M6", workloads, (q, i) => queries.Visited(q, workloads[q].StartIds[i]).Count);
            }

            RecordWriter records = ctx.Records;
            records.Ms("build", Clock.Ms(t0, t1));
            records.Bytes("rss_delta", rssAfter - rssBefore);
            if (fileSize is long size)
            {
                records.Bytes("file_size", size);
            }
            QueryProtocol.Write(records, results);
        }
    }

    /// <summary><c>VmRSS</c> after <c>GC.Collect(2, GCCollectionMode.Forced, true, true)</c> (README 10 M2, M6).</summary>
    private static long RssAfterFullGc()
    {
        GC.Collect(2, GCCollectionMode.Forced, blocking: true, compacting: true);
        return ProcStatus.VmRssBytes();
    }
}
