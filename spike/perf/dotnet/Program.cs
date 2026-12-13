// C# benchmark skeleton (FEAT feat-3-spike-base, REQ-015). FEAT feat-1-spike-cs adds the benchmark commands:
// "run <job.json>" (launcher contract, spike/perf/README.md section 9.3; see Run.cs) and the untimed
// "check-identity <dataset_dir>..." (byte identity of every shard; see Canonical.cs).
// Keep the "env" command: scripts/env_capture.py runs it to record the runtime, the runtime settings,
// the package versions and the SQLite version of Microsoft.Data.Sqlite (REQ-006).
using System.Reflection;
using System.Runtime;
using System.Runtime.InteropServices;
using System.Text.Json;
using Microsoft.Data.Sqlite;

if (args.Length == 1 && args[0] == "env")
{
    return Env.Print();
}

// Check of the shared SQL definitions (FEAT feat-3-spike-base, Task 120.160); see SqlCheck.cs.
if (args.Length >= 1 && args[0] == "check-sql")
{
    return SqlCheck.Run(args[1..]);
}

// Untimed byte identity of every shard of each dataset (FEAT feat-1-spike-cs REQ-009); see Canonical.cs.
if (args.Length >= 1 && args[0] == "check-identity")
{
    return IdentityCommand.Run(args[1..]);
}

// One benchmark job, started by scripts/launcher.py (README 9.3); see Run.cs.
if (args.Length == 2 && args[0] == "run")
{
    return RunCommand.Execute(args[1]);
}

Console.Error.WriteLine(
    "usage: spike-bench env | check-sql <sql_dir> <tmp_dir> <dataset_dir>... | check-identity <dataset_dir>... | " +
    "run <job.json>");
return 2;

internal static class Env
{
    public static int Print()
    {
        string sqliteVersion;
        using (var connection = new SqliteConnection("Data Source=:memory:"))
        {
            connection.Open();
            using var command = connection.CreateCommand();
            command.CommandText = "select sqlite_version()";
            sqliteVersion = (string)command.ExecuteScalar()!;
        }

        var hash = Convert.ToHexStringLower(System.IO.Hashing.XxHash3.Hash("graphmgr"u8));

        var result = new Dictionary<string, object?>
        {
            ["runtime_version"] = Environment.Version.ToString(),
            ["framework_description"] = RuntimeInformation.FrameworkDescription,
            ["runtime_identifier"] = RuntimeInformation.RuntimeIdentifier,
            ["processor_count"] = Environment.ProcessorCount,
            ["server_gc"] = GCSettings.IsServerGC,
            ["gc_latency_mode"] = GCSettings.LatencyMode.ToString(),
            ["gc_concurrent"] = AppContext.GetData("System.GC.Concurrent")?.ToString(),
            ["tiered_compilation"] = AppContext.GetData("System.Runtime.TieredCompilation")?.ToString(),
            ["tiered_pgo"] = AppContext.GetData("System.Runtime.TieredPGO")?.ToString(),
            ["sqlite_version"] = sqliteVersion,
            ["xxh3_64_selftest"] = hash,
            ["assemblies"] = new Dictionary<string, string?>
            {
                ["System.IO.Hashing"] = Version(typeof(System.IO.Hashing.XxHash3)),
                ["Microsoft.Data.Sqlite"] = Version(typeof(SqliteConnection)),
                ["SQLitePCLRaw.core"] = Version(typeof(SQLitePCL.raw)),
                ["JsonSchema.Net"] = Version(typeof(Json.Schema.JsonSchema)),
                ["NJsonSchema"] = Version(typeof(NJsonSchema.JsonSchema)),
            },
        };
        Console.WriteLine(JsonSerializer.Serialize(result));
        return 0;
    }

    private static string? Version(Type type) =>
        type.Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion;
}
