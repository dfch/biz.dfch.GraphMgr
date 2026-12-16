// Job file of the launcher contract (spike/perf/README.md section 9.3, FEAT feat-1-spike-cs Design Notes
// "Process contract"). The launcher writes <work_dir>/job.json and passes its path as the last argument of
// "spike-bench run <job.json>". Every field is read; a missing, unknown or mistyped field is a contract error.
using System.Text.Json;

/// <summary>Process-level series values of a job (README 9.1, 9.3); <c>null</c> where not applicable.</summary>
internal sealed record JobSeries(string? Cache, int? Changes);

/// <summary>One job: one benchmark process (README 9.1, 9.3).</summary>
internal sealed record Job(
    string JobId,
    string Lang,
    string Variant,
    string Lib,
    string Measurement,
    string Host,
    string HostRun,
    string Size,
    int Ratio,
    int ShardChars,
    int Run,
    JobSeries Series,
    int Parallelism,
    int Seed,
    string DatasetDir,
    string DataDir,
    string WorkDir,
    string? CacheDb,
    string RecordsPath,
    string SpikePerfDir)
{
    private static readonly string[] Fields =
    [
        "job_id", "lang", "variant", "lib", "measurement", "host", "host_run", "size", "ratio", "shard_chars", "run",
        "series", "parallelism", "seed", "dataset_dir", "data_dir", "work_dir", "cache_db", "records_path",
        "spike_perf_dir",
    ];

    private static readonly string[] SeriesFields = ["cache", "changes"];

    /// <summary>The parallel variants: every parallel step uses exactly <see cref="Parallelism"/> workers.</summary>
    public bool IsParallel => Variant is "par" or "par-sgc";

    /// <summary><c>params.threads</c> (REQ-002): <c>P</c> in the parallel variants, 1 in all others.</summary>
    public int Threads => IsParallel ? Parallelism : 1;

    /// <summary>Options for every parallel step: exactly <c>P</c> = <c>job.parallelism</c> workers (REQ-002).</summary>
    public ParallelOptions ParallelOptions => new() { MaxDegreeOfParallelism = Parallelism };

    /// <summary>Reads and checks the job file.</summary>
    /// <exception cref="JobFileException">The file does not follow the job file contract.</exception>
    public static Job Load(string path)
    {
        using var doc = JsonDocument.Parse(File.ReadAllBytes(path));
        var root = doc.RootElement;
        CheckKeys(root, Fields, "job");
        var series = root.GetProperty("series");
        CheckKeys(series, SeriesFields, "job.series");
        var job = new Job(
            JobId: Str(root, "job_id"),
            Lang: Str(root, "lang"),
            Variant: Str(root, "variant"),
            Lib: Str(root, "lib"),
            Measurement: Str(root, "measurement"),
            Host: Str(root, "host"),
            HostRun: Str(root, "host_run"),
            Size: Str(root, "size"),
            Ratio: Int(root, "ratio"),
            ShardChars: Int(root, "shard_chars"),
            Run: Int(root, "run"),
            Series: new JobSeries(StrOrNull(series, "cache"), IntOrNull(series, "changes")),
            Parallelism: Int(root, "parallelism"),
            Seed: Int(root, "seed"),
            DatasetDir: Str(root, "dataset_dir"),
            DataDir: Str(root, "data_dir"),
            WorkDir: Str(root, "work_dir"),
            CacheDb: StrOrNull(root, "cache_db"),
            RecordsPath: Str(root, "records_path"),
            SpikePerfDir: Str(root, "spike_perf_dir"));
        if (job.Parallelism < 1)
        {
            throw new JobFileException($"job.parallelism {job.Parallelism} < 1");
        }
        return job;
    }

    private static void CheckKeys(JsonElement obj, string[] keys, string what)
    {
        if (obj.ValueKind != JsonValueKind.Object)
        {
            throw new JobFileException($"{what} is not an object");
        }
        var present = obj.EnumerateObject().Select(p => p.Name).ToHashSet(StringComparer.Ordinal);
        var missing = keys.Where(k => !present.Contains(k)).ToList();
        var unknown = present.Where(k => !keys.Contains(k)).Order(StringComparer.Ordinal).ToList();
        if (missing.Count > 0 || unknown.Count > 0)
        {
            throw new JobFileException(
                $"{what}: missing [{string.Join(", ", missing)}], unknown [{string.Join(", ", unknown)}]");
        }
    }

    private static string Str(JsonElement obj, string key) =>
        StrOrNull(obj, key) ?? throw new JobFileException($"job field {key} is null");

    private static string? StrOrNull(JsonElement obj, string key)
    {
        var e = obj.GetProperty(key);
        return e.ValueKind switch
        {
            JsonValueKind.String => e.GetString(),
            JsonValueKind.Null => null,
            _ => throw new JobFileException($"job field {key} is not a string: {e.GetRawText()}"),
        };
    }

    private static int Int(JsonElement obj, string key) =>
        IntOrNull(obj, key) ?? throw new JobFileException($"job field {key} is null");

    private static int? IntOrNull(JsonElement obj, string key)
    {
        var e = obj.GetProperty(key);
        if (e.ValueKind == JsonValueKind.Null)
        {
            return null;
        }
        return e.ValueKind == JsonValueKind.Number && e.TryGetInt32(out int value)
            ? value
            : throw new JobFileException($"job field {key} is not an integer: {e.GetRawText()}");
    }
}

/// <summary>The job file does not follow the contract of README 9.3 (exit code 2, recorded by the launcher).</summary>
internal sealed class JobFileException(string message) : Exception(message);
