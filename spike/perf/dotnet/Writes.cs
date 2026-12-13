// The write path of the C# spike (FEAT feat-1-spike-cs REQ-005, REQ-009; spike/perf/README.md sections 6.4, 9.4,
// 9.5, 10 M3): write lists, applying one entry to the in-memory store and its shard file, and the write checks.
// Used by M3 (Task 130.110) and reused by M4b, M4c and M6w (Phase 145):
//   WriteEntry.ReadList   reads writes/<list>.jsonl of the dataset (untimed)
//   ShardWriter.Check     the "old" check before every applied change (untimed), returns the entity and its shard
//   ShardWriter.Apply     the timed M3 operation: set updated, serialize the shard, write <shard>.tmp, rename
//                         (with fsync: fsync the temporary file, rename, fsync the directory)
//   ShardWriter.WriteTemp / Replace   the same operation in two steps (M4c takes t_w between them; M6w writes bytes
//                         it serialized from SQLite rows)
//   WriteCheck.AfterWrite the first-10-shards check against the expected bytes of README 6.4 (untimed)
// Every write replaces the shard by temporary file and rename, which breaks the run copy's hard link and never
// modifies the dataset file (README 9.5); ShardWriter refuses a data directory that is the dataset directory.
using System.Buffers.Text;
using System.Text;
using System.Text.Json;

/// <summary>One entry of a write list (README 6.4): set <c>updated</c> of entity <see cref="Id"/> from
/// <see cref="Old"/> to <see cref="New"/>.</summary>
internal sealed record WriteEntry(
    int Seq, EntityKind Kind, Guid Id, string IdText, string Shard, string OldText, string NewText)
{
    public readonly Timestamp Old = Timestamp.FromUtf8(Encoding.ASCII.GetBytes(OldText));

    public readonly Timestamp New = Timestamp.FromUtf8(Encoding.ASCII.GetBytes(NewText));

    /// <summary>README 12.1 <c>params.kind</c>: <c>node</c> or <c>edge</c>.</summary>
    public string KindName => Kind == EntityKind.Node ? "node" : "edge";

    /// <summary>Reads <c>&lt;datasetDir&gt;/writes/&lt;list&gt;.jsonl</c> (lists are read from the dataset, README 9.3).</summary>
    /// <exception cref="CheckFailedException">An entry does not follow README 6.4.</exception>
    public static List<WriteEntry> ReadList(string datasetDir, string list)
    {
        var result = new List<WriteEntry>();
        string path = Path.Combine(datasetDir, "writes", list + ".jsonl");
        foreach (string line in File.ReadLines(path))
        {
            try
            {
                using var doc = JsonDocument.Parse(line);
                JsonElement e = doc.RootElement;
                string field = e.GetProperty("field").GetString()!;
                string kind = e.GetProperty("kind").GetString()!;
                string id = e.GetProperty("id").GetString()!;
                if (field != "updated" || kind is not ("node" or "edge") ||
                    !Utf8Parser.TryParse(Encoding.ASCII.GetBytes(id), out Guid guid, out int n, 'D') || n != 36)
                {
                    throw new FormatException($"field {field}, kind {kind}, id {id}");
                }
                result.Add(new WriteEntry(
                    Seq: e.GetProperty("seq").GetInt32(),
                    Kind: kind == "node" ? EntityKind.Node : EntityKind.Edge,
                    Id: guid,
                    IdText: id,
                    Shard: e.GetProperty("shard").GetString()!,
                    OldText: e.GetProperty("old").GetString()!,
                    NewText: e.GetProperty("new").GetString()!));
            }
            catch (Exception x) when (x is JsonException or FormatException or KeyNotFoundException
                                          or InvalidOperationException)
            {
                throw new CheckFailedException($"write list {list}:{result.Count + 1}: {x.Message}");
            }
        }
        return result;
    }
}

/// <summary>Applies write-list entries to a store and to the shard files of its data directory (README 6.4, 10 M3).
/// Single-threaded; one instance per series (data directory and fsync mode).</summary>
internal sealed class ShardWriter : IDisposable
{
    private readonly CanonicalSerializer serializer = new();
    private readonly Dictionary<string, (string Path, string Temp, byte[] DirUtf8Z)> paths =
        new(StringComparer.Ordinal);

    /// <param name="store">The store loaded from <paramref name="dataDir"/>; <c>null</c> where no store exists (M6w
    /// writes bytes serialized from SQLite rows and checks <c>old</c> in SQLite).</param>
    /// <param name="dataDir">A run copy (README 9.5), never the dataset directory.</param>
    /// <param name="datasetDir">The dataset directory, only to refuse writing into it.</param>
    /// <param name="fsync">With fsync: <c>fsync</c> the temporary file, rename, <c>fsync</c> the directory.</param>
    /// <exception cref="CheckFailedException"><paramref name="dataDir"/> is the dataset directory.</exception>
    public ShardWriter(Store? store, string dataDir, string datasetDir, bool fsync)
    {
        if (Posix.SameFile(dataDir, datasetDir))
        {
            throw new CheckFailedException($"write: data_dir {dataDir} is the dataset directory (README 9.5)");
        }
        Store = store;
        DataDir = dataDir;
        Fsync = fsync;
    }

    public Store? Store { get; }

    public string DataDir { get; }

    public bool Fsync { get; }

    /// <summary>The <c>old</c> check before an applied change (README 6.4, 9.4; REQ-009), untimed: the entity exists,
    /// has the entry's kind and shard, and its current <c>updated</c> equals <c>old</c>.</summary>
    /// <param name="list">The list name, for the reason.</param>
    /// <exception cref="CheckFailedException">Reason <c>old check: ...</c>.</exception>
    public (Entity Entity, Shard Shard) Check(WriteEntry entry, string list)
    {
        Store store = Store ?? throw new InvalidOperationException("ShardWriter.Check needs a store");
        string where = $"old check: {list} seq {entry.Seq}: {entry.KindName} {entry.IdText}";
        if (!store.ById.TryGetValue(entry.Id, out Entity? entity) || entity.Kind != entry.Kind)
        {
            throw new CheckFailedException($"{where}: no such {entry.KindName} in the store");
        }
        string shardPath = Store.RelativePath(entry.Kind, store.Prefix(entry.Id));
        if (shardPath != entry.Shard || !store.ShardsByPath.TryGetValue(shardPath, out Shard? shard))
        {
            throw new CheckFailedException($"{where}: shard {entry.Shard} is not the entity's shard {shardPath}");
        }
        ReadOnlySpan<byte> current = entity.Updated;
        ReadOnlySpan<byte> old = entry.Old;
        if (!current.SequenceEqual(old))
        {
            throw new CheckFailedException($"{where}: updated {entity.Updated} != old {entry.OldText}");
        }
        return (entity, shard);
    }

    /// <summary>The timed M3 operation (README 10): set <c>updated</c>, serialize the entity's whole shard to
    /// <c>&lt;shard&gt;.tmp</c>, rename it over the shard (with fsync: fsync the temporary file before and the
    /// directory after the rename).</summary>
    public void Apply(Entity entity, Shard shard, WriteEntry entry)
    {
        entity.Updated = entry.New;
        WriteTemp(shard);
        Replace(shard.RelativePath);
    }

    /// <summary>Step 1: serializes <paramref name="shard"/> from the store to <c>&lt;shard&gt;.tmp</c> (with fsync:
    /// <c>fsync</c>-ed).</summary>
    public void WriteTemp(Shard shard) => WriteTemp(shard.RelativePath, serializer.Serialize(shard));

    /// <summary>Step 1 with given bytes (M6w serializes SQLite rows): writes <c>&lt;shard&gt;.tmp</c>.</summary>
    public void WriteTemp(string shardPath, ReadOnlySpan<byte> bytes)
    {
        var (_, temp, _) = PathsOf(shardPath);
        using var handle = File.OpenHandle(temp, FileMode.Create, FileAccess.Write);
        RandomAccess.Write(handle, bytes, 0);
        if (Fsync)
        {
            RandomAccess.FlushToDisk(handle); // fsync(2)
        }
    }

    /// <summary>Step 2: renames <c>&lt;shard&gt;.tmp</c> over the shard (<c>rename(2)</c> through
    /// <c>File.Move</c> with overwrite); with fsync, then <c>fsync</c>s the shard's directory.</summary>
    public void Replace(string shardPath)
    {
        var (path, temp, dir) = PathsOf(shardPath);
        File.Move(temp, path, overwrite: true);
        if (Fsync)
        {
            Posix.FsyncDirectory(dir);
        }
    }

    public void Dispose() => serializer.Dispose();

    /// <summary>Absolute shard path, temporary path and the directory as UTF-8, computed once per shard.</summary>
    private (string Path, string Temp, byte[] DirUtf8Z) PathsOf(string shardPath)
    {
        if (!paths.TryGetValue(shardPath, out var p))
        {
            string path = Path.Combine(DataDir, shardPath);
            p = (path, path + ".tmp", Posix.Utf8Z(Path.GetDirectoryName(path)!));
            paths[shardPath] = p;
        }
        return p;
    }
}

/// <summary>The write check (README 6.4, 9.4; REQ-009), untimed: after each write to one of the first
/// <c>limit</c> distinct shards written in a series, the shard file equals the expected bytes: the original bytes
/// (from the dataset directory) with every earlier write of the series to that shard and this one applied by byte
/// replacement of <c>"updated":"&lt;old&gt;"</c> in the entity's line.</summary>
internal sealed class WriteCheck(string datasetDir, string dataDir, string list, int limit = 10)
{
    private readonly Dictionary<string, byte[]> expected = new(StringComparer.Ordinal);

    /// <summary>Distinct shards checked so far (at most <c>limit</c>).</summary>
    public int Shards => expected.Count;

    /// <summary>Writes checked so far (every write to a checked shard).</summary>
    public int Writes { get; private set; }

    /// <exception cref="CheckFailedException">Reason <c>write check: ...</c>.</exception>
    public void AfterWrite(WriteEntry entry)
    {
        if (!expected.TryGetValue(entry.Shard, out byte[]? bytes))
        {
            if (expected.Count == limit)
            {
                return;
            }
            bytes = File.ReadAllBytes(Path.Combine(datasetDir, entry.Shard));
            expected[entry.Shard] = bytes;
        }
        string where = $"write check: {list} seq {entry.Seq}: {entry.Shard}";
        if (!ReplaceUpdated(bytes, entry))
        {
            throw new CheckFailedException($"{where}: no line of {entry.IdText} with \"updated\":\"{entry.OldText}\"");
        }
        byte[] written = File.ReadAllBytes(Path.Combine(dataDir, entry.Shard));
        if (!written.AsSpan().SequenceEqual(bytes))
        {
            throw new CheckFailedException($"{where}: {ByteIdentity.Difference(written, bytes)}");
        }
        Writes++;
    }

    /// <summary>README 6.4 byte replacement in place (both values have 24 bytes): in the line that starts with
    /// <c>{"id":"&lt;id&gt;",</c>, the substring <c>"updated":"&lt;old&gt;"</c> (exactly once) becomes
    /// <c>"updated":"&lt;new&gt;"</c>.</summary>
    /// <returns><c>false</c> if there is no such line or substring.</returns>
    public static bool ReplaceUpdated(byte[] content, WriteEntry entry)
    {
        byte[] key = Encoding.ASCII.GetBytes($"{{\"id\":\"{entry.IdText}\",");
        byte[] old = Encoding.ASCII.GetBytes($"\"updated\":\"{entry.OldText}\"");
        byte[] @new = Encoding.ASCII.GetBytes($"\"updated\":\"{entry.NewText}\"");
        Span<byte> data = content;
        int start = 0;
        while (start < data.Length)
        {
            int length = data[start..].IndexOf((byte)'\n');
            if (length < 0)
            {
                length = data.Length - start;
            }
            Span<byte> line = data.Slice(start, length);
            if (line.StartsWith(key))
            {
                int at = line.IndexOf(old);
                if (at < 0 || line[(at + old.Length)..].IndexOf(old) >= 0)
                {
                    return false;
                }
                @new.CopyTo(line[at..]);
                return true;
            }
            start += length + 1;
        }
        return false;
    }
}
