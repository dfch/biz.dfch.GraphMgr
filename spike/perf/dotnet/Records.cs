// Result records written by the benchmark (spike/perf/README.md sections 9.3, 11, 12; FEAT feat-1-spike-cs REQ-010).
// One compact JSON line per value, all fields of README 12.1 in its key order, appended to job.records_path. The
// identity and process-level series fields are copied from the job; the launcher fields (params.limit_bytes,
// peak_pss_bytes, peak_rss_bytes, peak_hwm_bytes, machine_load, cached_share, bench_commit, override) are null.
// Records are written outside every timed region.
using System.Globalization;
using System.Runtime;
using System.Text.Json;

/// <summary>Unit of a record value (README 12.1).</summary>
internal enum Unit
{
    Ms,
    Bytes,
    Count,
}

/// <summary>In-process series values of a record (README 12.1 <c>params</c>); <c>null</c> where not applicable.</summary>
internal sealed record InProcessSeries(bool? Fsync = null, string? Kind = null, string? Query = null)
{
    public static readonly InProcessSeries None = new();
}

/// <summary><c>params.runtime</c> of README 11, read once per process at start.</summary>
internal sealed record RuntimeInfo(
    string RuntimeVersion,
    bool GcServer,
    bool GcConcurrent,
    bool TieredCompilation,
    bool TieredPgo,
    bool ReadyToRun,
    int ProcessorCount,
    string? GcNoAffinitize)
{
    /// <summary>The effective settings of this process.</summary>
    public static RuntimeInfo Read() => new(
        RuntimeVersion: Environment.Version.ToString(),
        GcServer: GCSettings.IsServerGC,
        // Effective: background (concurrent) GC gives the latency mode Interactive, without it the mode is Batch.
        GcConcurrent: GCSettings.LatencyMode != GCLatencyMode.Batch,
        TieredCompilation: Setting("System.Runtime.TieredCompilation", "TieredCompilation"),
        TieredPgo: Setting("System.Runtime.TieredPGO", "TieredPGO"),
        // The app is not ReadyToRun-compiled (no PublishReadyToRun; the launcher runs the build output).
        ReadyToRun: false,
        ProcessorCount: Environment.ProcessorCount,
        GcNoAffinitize: Environment.GetEnvironmentVariable("DOTNET_GCNoAffinitize"));

    /// <summary>A boolean runtime setting: <c>DOTNET_</c> variable, else runtimeconfig property, else default on.</summary>
    private static bool Setting(string property, string knob)
    {
        string? env = Environment.GetEnvironmentVariable("DOTNET_" + knob);
        if (env is not null)
        {
            return env != "0";
        }
        return AppContext.GetData(property) switch
        {
            bool b => b,
            string s when bool.TryParse(s, out bool b) => b,
            _ => true,
        };
    }

    public void Write(Utf8JsonWriter w)
    {
        w.WriteStartObject();
        w.WriteString("runtime_version", RuntimeVersion);
        w.WriteBoolean("gc_server", GcServer);
        w.WriteBoolean("gc_concurrent", GcConcurrent);
        w.WriteBoolean("tiered_compilation", TieredCompilation);
        w.WriteBoolean("tiered_pgo", TieredPgo);
        w.WriteBoolean("ready_to_run", ReadyToRun);
        w.WriteNumber("processor_count", ProcessorCount);
        w.WriteStringOrNull("gc_no_affinitize", GcNoAffinitize);
        w.WriteEndObject();
    }
}

/// <summary>Appends the records of one job to <c>records_path</c>.</summary>
internal sealed class RecordWriter(Job job, RuntimeInfo runtime) : IDisposable
{
    private readonly string gc = runtime.GcServer ? "server" : "workstation";

    // README 12.1: parser null for M4 (and M7); every other C# measurement parses with System.Text.Json.
    private readonly string? parser = job.Measurement == "M4" ? null : "system-text-json";

    private FileStream? stream;

    /// <summary><c>params.sqlite_version</c>: set by the SQLite variants (<c>select sqlite_version()</c>).</summary>
    public string? SqliteVersion { get; set; }

    /// <summary>Number of <c>failed</c> records written; the process exits 3 if it is not 0 (README 9.3).</summary>
    public int FailedCount { get; private set; }

    /// <summary>An <c>ok</c> duration in ms, rounded to three decimals (README 9.1).</summary>
    public void Ms(string metric, double ms, InProcessSeries? series = null, string? measurement = null) =>
        Write(metric, Math.Round(ms, 3), Unit.Ms, "ok", null, series, measurement);

    /// <summary>An <c>ok</c> count.</summary>
    public void Count(string metric, long value, InProcessSeries? series = null, string? measurement = null) =>
        Write(metric, value, Unit.Count, "ok", null, series, measurement);

    /// <summary>An <c>ok</c> size in bytes.</summary>
    public void Bytes(string metric, long value, InProcessSeries? series = null, string? measurement = null) =>
        Write(metric, value, Unit.Bytes, "ok", null, series, measurement);

    /// <summary>A latency quantity (README 12.2): <c>&lt;q&gt;_p50</c>, <c>&lt;q&gt;_p95</c>, <c>&lt;q&gt;_p99</c> in ms
    /// by nearest rank (README 9.1: the value at index <c>ceil(q × n) - 1</c> of the sorted durations) and
    /// <c>&lt;q&gt;_count</c>.</summary>
    public void Latency(
        string quantity, IReadOnlyCollection<double> durationsMs, InProcessSeries? series = null,
        string? measurement = null)
    {
        if (durationsMs.Count == 0)
        {
            throw new InvalidOperationException($"latency {quantity} without operations");
        }
        double[] sorted = [.. durationsMs];
        Array.Sort(sorted);
        int n = sorted.Length;
        foreach (int percent in (ReadOnlySpan<int>)[50, 95, 99])
        {
            // Integer ceil(percent × n / 100), free of floating-point rounding.
            Ms($"{quantity}_p{percent}", sorted[(percent * n + 99) / 100 - 1], series, measurement);
        }
        Count($"{quantity}_count", n, series, measurement);
    }

    /// <summary>A benchmark-written <c>failed</c> record (metric <c>run</c> covers the whole job, README 12.2).</summary>
    public void Failed(string metric, string reason, InProcessSeries? series = null, string? measurement = null)
    {
        Write(metric, null, null, "failed", reason, series, measurement);
        FailedCount++;
        // The launcher keeps the last stderr lines in the job log (and in the reason of a failed prep-cache job).
        Console.Error.WriteLine($"spike-bench run: failed {measurement ?? job.Measurement}/{metric}: {reason}");
    }

    public void Dispose() => stream?.Dispose();

    private void Write(
        string metric, object? value, Unit? unit, string status, string? reason, InProcessSeries? series,
        string? measurement)
    {
        series ??= InProcessSeries.None;
        var buffer = new MemoryStream(1024);
        using (var w = new Utf8JsonWriter(buffer))
        {
            w.WriteStartObject();
            w.WriteString("lang", job.Lang);
            w.WriteString("variant", job.Variant);
            w.WriteString("lib", job.Lib);
            w.WriteString("host", job.Host);
            w.WriteString("host_run", job.HostRun);
            w.WriteString("measurement", measurement ?? job.Measurement);
            w.WriteString("metric", metric);
            w.WriteString("size", job.Size);
            w.WriteNumber("ratio", job.Ratio);
            w.WriteNumber("shard_chars", job.ShardChars);
            switch (value)
            {
                case double d:
                    w.WriteNumber("value", d);
                    break;
                case long l:
                    w.WriteNumber("value", l);
                    break;
                default:
                    w.WriteNull("value");
                    break;
            }
            w.WriteStringOrNull("unit", unit switch
            {
                Unit.Ms => "ms",
                Unit.Bytes => "bytes",
                Unit.Count => "count",
                _ => null,
            });
            w.WriteNumber("run", job.Run);
            w.WriteString("status", status);
            w.WriteStringOrNull("reason", reason);
            w.WriteString("timestamp",
                DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture));
            WriteParams(w, series);
            w.WriteEndObject();
        }
        buffer.WriteByte((byte)'\n');
        stream ??= new FileStream(job.RecordsPath, FileMode.Append, FileAccess.Write, FileShare.Read);
        buffer.WriteTo(stream);
        stream.Flush();
    }

    private void WriteParams(Utf8JsonWriter w, InProcessSeries series)
    {
        w.WriteStartObject("params");
        w.WriteString("job_id", job.JobId);
        w.WriteStringOrNull("cache", job.Series.Cache);
        w.WriteNumberOrNull("changes", job.Series.Changes);
        w.WriteBooleanOrNull("fsync", series.Fsync);
        w.WriteStringOrNull("kind", series.Kind);
        w.WriteStringOrNull("query", series.Query);
        w.WriteNumber("threads", job.Threads);
        w.WriteNumber("workers", 0);
        w.WriteString("gc", gc);
        w.WriteStringOrNull("parser", parser);
        w.WritePropertyName("runtime");
        runtime.Write(w);
        w.WriteNumber("seed", job.Seed);
        w.WriteStringOrNull("sqlite_version", SqliteVersion);
        // Launcher fields (README 9.3 step 6): left null, the launcher fills them.
        foreach (string key in (ReadOnlySpan<string>)
                 ["limit_bytes", "peak_pss_bytes", "peak_rss_bytes", "peak_hwm_bytes", "machine_load",
                  "cached_share", "bench_commit", "override"])
        {
            w.WriteNull(key);
        }
        w.WriteEndObject();
    }
}

/// <summary>Nullable writes: a <c>null</c> value is written as JSON <c>null</c> (README 12.1: every key present).</summary>
internal static class JsonWriterExtensions
{
    public static void WriteStringOrNull(this Utf8JsonWriter w, string name, string? value)
    {
        if (value is null)
        {
            w.WriteNull(name);
        }
        else
        {
            w.WriteString(name, value);
        }
    }

    public static void WriteNumberOrNull(this Utf8JsonWriter w, string name, int? value)
    {
        if (value is int v)
        {
            w.WriteNumber(name, v);
        }
        else
        {
            w.WriteNull(name);
        }
    }

    public static void WriteBooleanOrNull(this Utf8JsonWriter w, string name, bool? value)
    {
        if (value is bool v)
        {
            w.WriteBoolean(name, v);
        }
        else
        {
            w.WriteNull(name);
        }
    }
}
