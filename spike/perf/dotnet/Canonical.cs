// Canonical shard serializer and byte-identity check of the C# spike (FEAT feat-1-spike-cs REQ-009, Task 130.100;
// spike/perf/README.md sections 4.5, 5, 6.5, 9.4), and the untimed command
//   spike-bench check-identity <dataset_dir>...
// which loads each dataset and serializes every shard from memory against the file bytes (run in the smoke phase over
// every s10k and s100k dataset, where M3 does not run; outside the matrix, like scripts/check_sql.py).
//
// Encoding (README 5): Utf8JsonWriter with JavaScriptEncoder.UnsafeRelaxedJsonEscaping, which escapes only '"' (as
// \") and '\' (as \\) among the printable ASCII characters (the default encoder would also escape <, >, &, ' and +);
// compact output; keys in the fixed order of README 4.5; optional keys (description, ref) left out when absent; ids
// in lowercase "D" format; timestamps written as their raw 24 bytes; attrs written as the raw JSON of the line;
// "\n" after every line.
using System.Buffers;
using System.Text.Encodings.Web;
using System.Text.Json;

/// <summary>Serializes the entities of a shard canonically (README 5). Not thread-safe: one per thread; the
/// returned bytes stay valid until the next call.</summary>
internal sealed class CanonicalSerializer : IDisposable
{
    private static readonly JsonWriterOptions Options = new()
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        Indented = false,
        // The writer only ever writes one well-formed object per line; Reset() starts every line at the root.
        SkipValidation = true,
    };

    private static readonly JsonEncodedText Id = JsonEncodedText.Encode("id");
    private static readonly JsonEncodedText Type = JsonEncodedText.Encode("type");
    private static readonly JsonEncodedText SchemaVersion = JsonEncodedText.Encode("schema_version");
    private static readonly JsonEncodedText Created = JsonEncodedText.Encode("created");
    private static readonly JsonEncodedText Updated = JsonEncodedText.Encode("updated");
    private static readonly JsonEncodedText Name = JsonEncodedText.Encode("name");
    private static readonly JsonEncodedText Description = JsonEncodedText.Encode("description");
    private static readonly JsonEncodedText Ref = JsonEncodedText.Encode("ref");
    private static readonly JsonEncodedText Src = JsonEncodedText.Encode("src");
    private static readonly JsonEncodedText Dst = JsonEncodedText.Encode("dst");
    private static readonly JsonEncodedText Directed = JsonEncodedText.Encode("directed");
    private static readonly JsonEncodedText AttrsKey = JsonEncodedText.Encode("attrs");

    private readonly ArrayBufferWriter<byte> buffer = new(1 << 16);
    private readonly Utf8JsonWriter writer;

    public CanonicalSerializer()
    {
        writer = new Utf8JsonWriter(buffer, Options);
    }

    /// <summary>The bytes of the whole shard file: every entity in shard order, one line each.</summary>
    public ReadOnlySpan<byte> Serialize(Shard shard)
    {
        buffer.ResetWrittenCount();
        foreach (Entity entity in shard.Entities)
        {
            writer.Reset();
            if (entity is Node node)
            {
                WriteNode(node);
            }
            else
            {
                WriteEdge((Edge)entity);
            }
            writer.Flush();
            buffer.GetSpan(1)[0] = (byte)'\n';
            buffer.Advance(1);
        }
        return buffer.WrittenSpan;
    }

    public void Dispose() => writer.Dispose();

    private void WriteNode(Node n)
    {
        writer.WriteStartObject();
        writer.WriteString(Id, n.Id);
        writer.WriteString(Type, n.Type);
        writer.WriteNumber(SchemaVersion, n.SchemaVersion);
        writer.WriteString(Created, n.Created);
        writer.WriteString(Updated, n.Updated);
        writer.WriteString(Name, n.Name);
        if (n.Description is not null)
        {
            writer.WriteString(Description, n.Description);
        }
        if (n.Ref is not null)
        {
            writer.WriteString(Ref, n.Ref);
        }
        writer.WritePropertyName(AttrsKey);
        writer.WriteRawValue(n.Attrs, skipInputValidation: true);
        writer.WriteEndObject();
    }

    private void WriteEdge(Edge e)
    {
        writer.WriteStartObject();
        writer.WriteString(Id, e.Id);
        writer.WriteString(Type, e.Type);
        writer.WriteString(Src, e.Src);
        writer.WriteString(Dst, e.Dst);
        writer.WriteBoolean(Directed, e.Directed);
        writer.WriteNumber(SchemaVersion, e.SchemaVersion);
        writer.WriteString(Created, e.Created);
        writer.WriteString(Updated, e.Updated);
        writer.WritePropertyName(AttrsKey);
        writer.WriteRawValue(e.Attrs, skipInputValidation: true);
        writer.WriteEndObject();
    }
}

/// <summary>Byte identity (README 9.4): serializing an unchanged shard from memory reproduces its file.</summary>
internal static class ByteIdentity
{
    /// <summary>The shard paths of <c>samples/byte-identity.txt</c> (README 6.5), relative to the data directory.</summary>
    public static List<string> SampleList(string datasetDir) =>
        [.. File.ReadAllLines(Path.Combine(datasetDir, "samples", "byte-identity.txt")).Where(l => l.Length > 0)];

    /// <summary>Serializes each shard from <paramref name="store"/> and compares it with its file in
    /// <paramref name="dataDir"/>.</summary>
    /// <returns>The number of bytes compared.</returns>
    /// <exception cref="CheckFailedException">A shard is unknown or differs (reason <c>byte identity: ...</c>).</exception>
    public static long Check(Store store, string dataDir, IEnumerable<string> shardPaths)
    {
        using var serializer = new CanonicalSerializer();
        long bytes = 0;
        foreach (string path in shardPaths)
        {
            if (!store.ShardsByPath.TryGetValue(path, out Shard? shard))
            {
                throw new CheckFailedException($"byte identity: {path} is not a shard of the store");
            }
            byte[] file = File.ReadAllBytes(Path.Combine(dataDir, path));
            ReadOnlySpan<byte> written = serializer.Serialize(shard);
            if (!written.SequenceEqual(file))
            {
                throw new CheckFailedException($"byte identity: {path}: {Difference(written, file)}");
            }
            bytes += file.Length;
        }
        return bytes;
    }

    /// <summary>Where two byte strings first differ, with the line number and a short excerpt.</summary>
    public static string Difference(ReadOnlySpan<byte> actual, ReadOnlySpan<byte> expected)
    {
        int i = actual.CommonPrefixLength(expected);
        int line = expected[..Math.Min(i, expected.Length)].Count((byte)'\n') + 1;
        return $"differs at byte {i} (line {line}, {actual.Length} bytes written, {expected.Length} expected): " +
               $"written '{Excerpt(actual, i)}', expected '{Excerpt(expected, i)}'";
    }

    private static string Excerpt(ReadOnlySpan<byte> data, int at)
    {
        int from = Math.Max(0, at - 20);
        int to = Math.Min(data.Length, at + 20);
        return from >= to ? "" : System.Text.Encoding.ASCII.GetString(data[from..to]).Replace("\n", "\\n");
    }
}

/// <summary><c>spike-bench check-identity &lt;dataset_dir&gt;...</c>: untimed byte identity of every shard of each
/// dataset (REQ-009), plus the entity-count check of the load. Exit code 0 when every dataset passes, else 1.</summary>
internal static class IdentityCommand
{
    public static int Run(string[] datasetDirs)
    {
        if (datasetDirs.Length == 0)
        {
            Console.Error.WriteLine("usage: spike-bench check-identity <dataset_dir>...");
            return 2;
        }
        int passed = 0;
        foreach (string dir in datasetDirs)
        {
            string name = Path.GetFileName(Path.TrimEndingDirectorySeparator(dir));
            try
            {
                using var doc = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(dir, "expected", "counts.json")));
                int shardChars = doc.RootElement.GetProperty("shard_chars").GetInt32();
                long started = System.Diagnostics.Stopwatch.GetTimestamp();
                Store store = Store.Load(dir, shardChars, parallel: null, out _);
                CountCheck.Run(store, dir);
                long bytes = ByteIdentity.Check(store, dir, store.Shards.Select(s => s.RelativePath));
                double seconds = System.Diagnostics.Stopwatch.GetElapsedTime(started).TotalSeconds;
                Console.WriteLine($"PASS {name}: {store.Shards.Count} shards, {store.EntityCount} entities, " +
                                  $"{bytes} bytes byte-identical ({seconds:F1} s)");
                passed++;
            }
            catch (Exception e) when (e is CheckFailedException or IOException or JsonException
                                          or KeyNotFoundException)
            {
                Console.WriteLine($"FAIL {name}: {e.Message}");
            }
        }
        Console.WriteLine($"{passed} of {datasetDirs.Length} datasets pass");
        return passed == datasetDirs.Length ? 0 : 1;
    }
}
