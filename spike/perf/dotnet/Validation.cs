// M1b (load as M1 with JSON Schema validation) of the C# spike (FEAT feat-1-spike-cs REQ-004, Task 120.100;
// spike/perf/README.md sections 6.1, 6.2, 10, 12.2, 13), with the fixture check before any timing.
//
// Libraries (README 6.1, 12.3): jsonschema-net (JsonSchema.Net, draft 2020-12 copy; input JsonElement, so every parsed
// entity, its raw attrs included, is converted to a JsonElement) and njsonschema (NJsonSchema, draft 7 copy; input
// Newtonsoft JToken, so every line is parsed a second time). Both conversions are part of the validation time
// (validate_sum) and are also reported on their own (convert_sum, Design Notes "Schema validation").
using System.Buffers;
using System.Diagnostics;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using NJsonSchema.Validation;
using NetSchema = Json.Schema.JsonSchema;
using NSchema = NJsonSchema.JsonSchema;

internal static class ValidationMeasurements
{
    /// <summary>M1b in <c>st</c> (one thread) and <c>par</c>, <c>par-sgc</c> (<c>P</c> workers over shards), cache
    /// <c>warm</c> only. Order: schema preparation (timed, <c>schema_prepare</c>), fixture check (untimed; a mismatch is
    /// the job's failed record <c>fixture check: &lt;case&gt;</c>, exit 3, nothing timed), the load of M1 with every shard
    /// validated right after it is parsed, in the worker that parsed it; ready after load and validation.</summary>
    public static void M1b(BenchContext ctx)
    {
        Job job = ctx.Job;
        if (job.Variant is not ("st" or "par" or "par-sgc"))
        {
            throw new CheckFailedException($"M1b has no variant {job.Variant}");
        }
        if (job.Series.Cache != "warm")
        {
            throw new CheckFailedException($"M1b needs cache warm, got {job.Series.Cache ?? "null"}");
        }

        // Schema preparation: once per process; the prepared schemas are shared by all workers (read-only).
        long prepareStartNs = Stopwatch.GetTimestamp();
        SchemaLibrary library = SchemaLibrary.Prepare(job.Lib, job.DatasetDir);
        long preparedNs = Stopwatch.GetTimestamp();

        // README 6.2: before any timing, every fixture line must be classified exactly as expected.
        FixtureCheck.Run(library, job.DatasetDir);

        var validation = new ShardValidation(library);
        Store store = Store.Load(job.DataDir, job.ShardChars, job.IsParallel ? job.ParallelOptions : null,
            out LoadTiming timing, validation.Validate);
        ReadyPoint ready = ctx.SignalReady();

        // Correctness (README 9.4), outside every timed region.
        CountCheck.Run(store, job.DatasetDir);
        if (validation.Entities != store.EntityCount)
        {
            throw new CheckFailedException(
                $"validation: {validation.Entities} entities validated != {store.EntityCount} loaded");
        }

        RecordWriter records = ctx.Records;
        records.Ms("t1", ready.T1Ms);
        records.Ms("load_phase", Clock.Ms(timing.OpenNs, ready.TReadyNs));
        records.Ms("validate_sum", validation.ValidateNs / 1e6);
        records.Ms("schema_prepare", Clock.Ms(prepareStartNs, preparedNs));
        records.Ms("convert_sum", validation.ConvertNs / 1e6);
        records.Count("entities_validated", validation.Entities);
        GC.KeepAlive(store);
    }
}

/// <summary>The per-shard validation hook of <see cref="Store.Load"/> and its totals (thread-safe).</summary>
internal sealed class ShardValidation(SchemaLibrary library)
{
    private long validateNs;
    private long convertNs;
    private long entities;

    /// <summary>Sum over shards of the validation wall time, conversion included (README 12.2 <c>validate_sum</c>).</summary>
    public long ValidateNs => Interlocked.Read(ref validateNs);

    /// <summary>Sum over entities of the conversion to the library's input form (<c>convert_sum</c>).</summary>
    public long ConvertNs => Interlocked.Read(ref convertNs);

    public long Entities => Interlocked.Read(ref entities);

    /// <summary>Validates the parsed entities of one shard (line <c>i</c> of <paramref name="data"/> is entity
    /// <c>i</c>).</summary>
    /// <exception cref="CheckFailedException">An entity is invalid or has no schema.</exception>
    public void Validate(Shard shard, byte[] data)
    {
        long startNs = Stopwatch.GetTimestamp();
        long convert = library.ValidateShard(shard, data);
        long endNs = Stopwatch.GetTimestamp();
        Interlocked.Add(ref validateNs, endNs - startNs);
        Interlocked.Add(ref convertNs, convert);
        Interlocked.Add(ref entities, shard.Entities.Length);
    }
}

/// <summary>A schema-validation library with its prepared schemas (README 6.1: one schema per node and edge type).</summary>
internal abstract class SchemaLibrary
{
    /// <summary>Reads and prepares all schemas of the library's copy (README 6.1).</summary>
    /// <exception cref="CheckFailedException">Unknown library or a schema that does not build.</exception>
    public static SchemaLibrary Prepare(string lib, string datasetDir) => lib switch
    {
        JsonSchemaNetLibrary.Name => new JsonSchemaNetLibrary(datasetDir),
        NJsonSchemaLibrary.Name => new NJsonSchemaLibrary(datasetDir),
        _ => throw new CheckFailedException($"M1b has no C# library {lib}"),
    };

    /// <summary>The verdict for the JSON text of one fixture entity against <c>&lt;kind&gt;/&lt;schema&gt;.json</c>.</summary>
    public abstract bool IsValid(EntityKind kind, string schema, string entityJson);

    /// <summary>Validates every entity of a parsed shard.</summary>
    /// <returns>The conversion time in ns (sum over the shard's entities).</returns>
    /// <exception cref="CheckFailedException">An entity is invalid or its type has no schema.</exception>
    public abstract long ValidateShard(Shard shard, byte[] data);

    /// <summary>The schema files of one copy: (kind, type, path), node schemas then edge schemas.</summary>
    protected static IEnumerable<(EntityKind Kind, string Type, string Path)> SchemaFiles(string datasetDir,
        string copy)
    {
        foreach (EntityKind kind in (EntityKind[])[EntityKind.Node, EntityKind.Edge])
        {
            string dir = Path.Combine(datasetDir, "schemas", copy, kind == EntityKind.Node ? "node" : "edge");
            foreach (string path in Directory.GetFiles(dir, "*.json").Order(StringComparer.Ordinal))
            {
                yield return (kind, string.Intern(Path.GetFileNameWithoutExtension(path)), path);
            }
        }
    }

    protected static string KindName(EntityKind kind) => kind == EntityKind.Node ? "node" : "edge";

    protected static T Schema<T>(Dictionary<string, T>[] schemas, EntityKind kind, string type, Shard shard, int i) =>
        schemas[(int)kind].TryGetValue(type, out T? schema)
            ? schema
            : throw new CheckFailedException(
                $"validation: {shard.RelativePath}:{i + 1}: no schema {KindName(kind)}/{type}");

    protected static CheckFailedException Invalid(Shard shard, int i, Entity e) =>
        new($"validation: {shard.RelativePath}:{i + 1}: {e.Id:D} is invalid against {KindName(e.Kind)}/{e.Type}");
}

/// <summary>JsonSchema.Net (<c>jsonschema-net</c>), draft 2020-12 copy. Input form: a <see cref="JsonElement"/>
/// written from the parsed entity (raw attrs as they are) and parsed by <see cref="JsonDocument"/>.</summary>
internal sealed class JsonSchemaNetLibrary : SchemaLibrary
{
    public const string Name = "jsonschema-net";

    private static readonly JsonWriterOptions WriterOptions = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        SkipValidation = true,
    };

    private readonly Dictionary<string, NetSchema>[] schemas = [new(), new()];

    // Pass/fail only: the cheapest output format that still gives the verdict.
    private readonly Json.Schema.EvaluationOptions options = new() { OutputFormat = Json.Schema.OutputFormat.Flag };

    public JsonSchemaNetLibrary(string datasetDir)
    {
        // A local registry: no global state; each schema (no $id, README 6.1) gets its own base URI.
        var build = new Json.Schema.BuildOptions { SchemaRegistry = new Json.Schema.SchemaRegistry() };
        foreach (var (kind, type, path) in SchemaFiles(datasetDir, "draft-2020-12"))
        {
            var baseUri = new Uri($"https://graphmgr-spike.invalid/draft-2020-12/{KindName(kind)}/{type}.json");
            schemas[(int)kind][type] = NetSchema.FromText(File.ReadAllText(path), build, baseUri);
        }
    }

    public override bool IsValid(EntityKind kind, string schema, string entityJson)
    {
        using var doc = JsonDocument.Parse(entityJson);
        return schemas[(int)kind][schema].Evaluate(doc.RootElement, options).IsValid;
    }

    public override long ValidateShard(Shard shard, byte[] data)
    {
        var buffer = new ArrayBufferWriter<byte>(1024);
        using var writer = new Utf8JsonWriter(buffer, WriterOptions);
        Entity[] entities = shard.Entities;
        long convertNs = 0;
        for (int i = 0; i < entities.Length; i++)
        {
            Entity e = entities[i];
            NetSchema schema = Schema(schemas, e.Kind, e.Type, shard, i);
            long t0 = Stopwatch.GetTimestamp();
            buffer.ResetWrittenCount();
            writer.Reset(buffer);
            Write(writer, e);
            writer.Flush();
            using JsonDocument doc = JsonDocument.Parse(buffer.WrittenMemory);
            convertNs += Stopwatch.GetTimestamp() - t0;
            if (!schema.Evaluate(doc.RootElement, options).IsValid)
            {
                throw Invalid(shard, i, e);
            }
        }
        return convertNs;
    }

    /// <summary>The entity as a JSON object in the line format (README 4.5): optional keys only when present.</summary>
    private static void Write(Utf8JsonWriter w, Entity e)
    {
        w.WriteStartObject();
        w.WriteString("id"u8, e.Id);
        w.WriteString("type"u8, e.Type);
        if (e is Node n)
        {
            w.WriteNumber("schema_version"u8, n.SchemaVersion);
            w.WriteString("created"u8, (ReadOnlySpan<byte>)n.Created);
            w.WriteString("updated"u8, (ReadOnlySpan<byte>)n.Updated);
            w.WriteString("name"u8, n.Name);
            if (n.Description is not null)
            {
                w.WriteString("description"u8, n.Description);
            }
            if (n.Ref is not null)
            {
                w.WriteString("ref"u8, n.Ref);
            }
        }
        else
        {
            var edge = (Edge)e;
            w.WriteString("src"u8, edge.Src);
            w.WriteString("dst"u8, edge.Dst);
            w.WriteBoolean("directed"u8, edge.Directed);
            w.WriteNumber("schema_version"u8, edge.SchemaVersion);
            w.WriteString("created"u8, (ReadOnlySpan<byte>)edge.Created);
            w.WriteString("updated"u8, (ReadOnlySpan<byte>)edge.Updated);
        }
        w.WritePropertyName("attrs"u8);
        w.WriteRawValue(e.Attrs, skipInputValidation: true);
        w.WriteEndObject();
    }
}

/// <summary>NJsonSchema (<c>njsonschema</c>), draft 7 copy. Input form: a Newtonsoft <see cref="JToken"/> parsed
/// again from each line (dates left as strings).</summary>
internal sealed class NJsonSchemaLibrary : SchemaLibrary
{
    public const string Name = "njsonschema";

    private readonly Dictionary<string, NSchema>[] schemas = [new(), new()];

    public NJsonSchemaLibrary(string datasetDir)
    {
        foreach (var (kind, type, path) in SchemaFiles(datasetDir, "draft-07"))
        {
            schemas[(int)kind][type] = NSchema.FromJsonAsync(File.ReadAllText(path)).GetAwaiter().GetResult();
        }
    }

    public override bool IsValid(EntityKind kind, string schema, string entityJson) =>
        new JsonSchemaValidator().Validate(Parse(entityJson), schemas[(int)kind][schema], NJsonSchema.SchemaType.JsonSchema)
            .Count == 0;

    public override long ValidateShard(Shard shard, byte[] data)
    {
        // One validator per shard call: no validator instance is shared between workers.
        var validator = new JsonSchemaValidator();
        Entity[] entities = shard.Entities;
        long convertNs = 0;
        int start = 0;
        for (int i = 0; i < entities.Length; i++)
        {
            Entity e = entities[i];
            NSchema schema = Schema(schemas, e.Kind, e.Type, shard, i);
            int length = Array.IndexOf(data, (byte)'\n', start) - start;
            long t0 = Stopwatch.GetTimestamp();
            JToken token = Parse(Encoding.UTF8.GetString(data, start, length));
            convertNs += Stopwatch.GetTimestamp() - t0;
            if (validator.Validate(token, schema, NJsonSchema.SchemaType.JsonSchema).Count != 0)
            {
                throw Invalid(shard, i, e);
            }
            start += length + 1;
        }
        return convertNs;
    }

    /// <summary>Newtonsoft parse with dates left as strings (else timestamps would be validated as reformatted
    /// dates).</summary>
    private static JToken Parse(string json)
    {
        using var reader = new JsonTextReader(new StringReader(json)) { DateParseHandling = DateParseHandling.None };
        return JToken.ReadFrom(reader);
    }
}

/// <summary>README 6.2: every case of <c>fixtures/invalid-lines.jsonl</c> must get its <c>expected</c> verdict.</summary>
internal static class FixtureCheck
{
    /// <exception cref="CheckFailedException">A case got another verdict (or the library threw): reason
    /// <c>fixture check: &lt;case&gt;</c> with the first such case; every mismatch is logged on stderr.</exception>
    public static void Run(SchemaLibrary library, string datasetDir)
    {
        string path = Path.Combine(datasetDir, "fixtures", "invalid-lines.jsonl");
        var mismatches = new List<string>();
        int cases = 0;
        foreach (string line in File.ReadLines(path))
        {
            using var doc = JsonDocument.Parse(line);
            JsonElement root = doc.RootElement;
            string name = root.GetProperty("case").GetString()!;
            EntityKind kind = root.GetProperty("kind").GetString() switch
            {
                "node" => EntityKind.Node,
                "edge" => EntityKind.Edge,
                string k => throw new CheckFailedException($"fixture check: {name}: unknown kind {k}"),
                null => throw new CheckFailedException($"fixture check: {name}: kind is null"),
            };
            string schema = root.GetProperty("schema").GetString()!;
            bool expected = root.GetProperty("expected").GetString() switch
            {
                "valid" => true,
                "invalid" => false,
                string x => throw new CheckFailedException($"fixture check: {name}: unknown expected {x}"),
                null => throw new CheckFailedException($"fixture check: {name}: expected is null"),
            };
            string verdict;
            try
            {
                bool valid = library.IsValid(kind, schema, root.GetProperty("entity").GetRawText());
                verdict = valid ? "valid" : "invalid";
            }
            catch (Exception e) when (e is not CheckFailedException)
            {
                verdict = $"error {e.GetType().Name}: {e.Message}";
            }
            cases++;
            if (verdict != (expected ? "valid" : "invalid"))
            {
                mismatches.Add(name);
                Console.Error.WriteLine(
                    $"spike-bench run: fixture check: {name}: expected {(expected ? "valid" : "invalid")}, got {verdict}");
            }
        }
        if (cases == 0)
        {
            throw new CheckFailedException($"fixture check: no cases in {path}");
        }
        if (mismatches.Count > 0)
        {
            throw new CheckFailedException($"fixture check: {mismatches[0]}");
        }
    }
}
