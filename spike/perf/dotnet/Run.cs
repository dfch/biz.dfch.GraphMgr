// "spike-bench run <job.json>": the benchmark side of the launcher contract (spike/perf/README.md section 9.3;
// FEAT feat-1-spike-cs Design Notes "Process contract", ACC-009).
//
// Exit codes: 0 success (records written, ready signalled; prep-cache: no ready signal, no records); 3 the benchmark
// detected a failure and wrote at least one failed record; 2 the job file or the launcher environment does not
// follow the contract; 1 an unexpected error (stack trace on stderr, its last line names the error). The launcher
// records codes other than 0 and 3 itself.
using System.Diagnostics;
using System.Runtime;

/// <summary>A failure detected by the benchmark (README 9.3 exit code 3): written as a <c>failed</c> record.</summary>
/// <param name="metric"><c>run</c> to cover the whole job, else the affected metric (README 12.2).</param>
internal sealed class CheckFailedException(string reason, string metric = "run") : Exception(reason)
{
    public string Metric { get; } = metric;
}

/// <summary>What a measurement gets: the job, the record writer and the one ready signal of the process.</summary>
internal sealed class BenchContext(Job job, RecordWriter records, ReadySignal ready)
{
    public Job Job { get; } = job;

    public RecordWriter Records { get; } = records;

    /// <summary>The ready point, or <c>null</c> before <see cref="SignalReady"/>.</summary>
    public ReadyPoint? Ready => ready.Point;

    /// <summary>Signals ready at the measurement-specific point (README 9.3); exactly once per process.</summary>
    /// <returns>The clock read written to the pipe; record <c>T1Ms</c> as metric <c>t1</c> where README 12.2 lists it.</returns>
    public ReadyPoint SignalReady() =>
        Job.Measurement == Measurements.PrepCache
            ? throw new InvalidOperationException("prep-cache writes no ready signal (README 9.6)")
            : ready.Signal();
}

/// <summary>A measurement body: runs one job, writes its records and signals ready at its point.</summary>
/// <remarks>A detected failure is thrown as <see cref="CheckFailedException"/> or written with
/// <see cref="RecordWriter.Failed"/>; either way the process exits 3.</remarks>
internal delegate void Measurement(BenchContext context);

/// <summary>The C# job measurements (README 10, 13; prep-cache README 9.6) and their implementations.</summary>
internal static class Measurements
{
    public const string PrepCache = "prep-cache";

    /// <summary>Every job measurement of the C# spike; <c>null</c>: not implemented. M2 has no job of its own: the M1
    /// warm job writes the M2 records (README 10).</summary>
    public static readonly IReadOnlyDictionary<string, Measurement?> All = new Dictionary<string, Measurement?>
    {
        ["M1"] = LoadMeasurements.M1,
        ["M1b"] = ValidationMeasurements.M1b,
        ["M3"] = ChangeMeasurements.M3,
        ["M4"] = ChangeMeasurements.M4,
        ["M4b"] = ReactionMeasurements.M4b,
        ["M4c"] = ReactionMeasurements.M4c,
        ["M5"] = TraversalMeasurements.M5,
        ["M6"] = SqliteMeasurements.M6,
        ["M6d"] = SqliteModelMeasurements.M6d,
        ["M6w"] = SqliteModelMeasurements.M6w,
        ["M6c"] = SqliteModelMeasurements.M6c,
        ["M6c-o"] = SqliteModelMeasurements.M6cO,
        [PrepCache] = SqliteModelMeasurements.PrepCache,
    };
}

internal static class RunCommand
{
    private static readonly string[] Variants = ["st", "par", "par-sgc", "sqlite-mem", "sqlite-file"];

    public static int Execute(string jobPath)
    {
        Job job;
        ReadySignal ready;
        try
        {
            job = Job.Load(jobPath);
            ready = ReadySignal.FromEnvironment();
        }
        catch (Exception e) when (e is JobFileException or IOException or System.Text.Json.JsonException
                                      or KeyNotFoundException)
        {
            Console.Error.WriteLine($"spike-bench run: contract error: {e.Message}");
            return 2;
        }

        using var records = new RecordWriter(job, RuntimeInfo.Read());
        var context = new BenchContext(job, records, ready);
        try
        {
            CheckProcess(job);
            if (job.IsParallel)
            {
                EnsureWorkers(job.Parallelism);
            }
            if (!Measurements.All.TryGetValue(job.Measurement, out Measurement? measurement))
            {
                throw new CheckFailedException($"measurement {job.Measurement} is not a C# job measurement");
            }
            if (measurement is null)
            {
                throw new CheckFailedException($"measurement {job.Measurement} is not implemented yet");
            }
            measurement(context);
        }
        catch (CheckFailedException e)
        {
            records.Failed(e.Metric, e.Message);
            if (job.Measurement == "M1" && job.Series.Cache == "warm" && e.Metric == "run")
            {
                // README 10, 12.2: the M1 warm job also measures M2; its failure covers the M2 cells of the job too.
                records.Failed("run", e.Message, measurement: "M2");
            }
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(e);
            Console.Error.WriteLine($"spike-bench run: {e.GetType().Name}: {e.Message}");
            return 1;
        }

        if (records.FailedCount > 0)
        {
            return 3;
        }
        if (job.Measurement != Measurements.PrepCache && context.Ready is null)
        {
            Console.Error.WriteLine($"spike-bench run: {job.Measurement} returned without ready signal");
            return 1;
        }
        return 0;
    }

    /// <summary>Process-level checks before any measurement (README 9.3, 11; Design Notes).</summary>
    private static void CheckProcess(Job job)
    {
        // README 9.3: Stopwatch.GetTimestamp() must be CLOCK_MONOTONIC in ns, the launcher's clock for T0.
        if (Stopwatch.Frequency != 1_000_000_000)
        {
            throw new CheckFailedException($"Stopwatch.Frequency {Stopwatch.Frequency} != 1000000000");
        }
        if (job.Lang != "csharp")
        {
            throw new CheckFailedException($"job lang {job.Lang} is not csharp");
        }
        if (!Variants.Contains(job.Variant))
        {
            throw new CheckFailedException($"variant {job.Variant} is not a C# variant");
        }
        // README 11: the GC mode is chosen only by DOTNET_gcServer, which the launcher sets for par-sgc.
        bool wantServer = job.Variant == "par-sgc";
        if (GCSettings.IsServerGC != wantServer)
        {
            throw new CheckFailedException(
                $"variant {job.Variant} needs {(wantServer ? "server" : "workstation")} GC, " +
                $"the process runs {(GCSettings.IsServerGC ? "server" : "workstation")} GC");
        }
    }

    /// <summary>REQ-002: every parallel step uses exactly P workers. MaxDegreeOfParallelism caps them at P; a thread
    /// pool minimum of at least P lets all P start at once instead of being injected one by one.</summary>
    private static void EnsureWorkers(int p)
    {
        ThreadPool.GetMinThreads(out int workers, out int io);
        if (workers < p && !ThreadPool.SetMinThreads(p, io))
        {
            throw new InvalidOperationException($"ThreadPool.SetMinThreads({p}, {io}) failed");
        }
    }
}
