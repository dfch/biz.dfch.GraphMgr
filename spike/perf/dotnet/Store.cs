// In-memory store of the C# spike (FEAT feat-1-spike-cs REQ-002; spike/perf/README.md sections 4, 5, 10).
// Holds entities by id, outgoing and incoming adjacency per node, ids by type and entities per shard in file order.
// Reused by every measurement that loads (M1, M1b, M3, M4b, M4c, M5, M6, M6c-o); M1b validates each shard through
// the per-shard hook of Store.Load.
//
// Per entity it keeps everything the canonical encoding (README 5) needs to write the shard again byte for byte
// (Phase 130): the fixed key order is implied by the entity kind, optional keys are null when absent (never written as
// null), timestamps are the raw 24 UTF-8 bytes (never parsed into a date), attrs is the raw UTF-8 JSON of the line.
using System.Buffers.Text;
using System.Runtime.CompilerServices;
using System.Text;
using System.Text.Json;

/// <summary>A timestamp as its raw 24 UTF-8 bytes <c>yyyy-MM-ddTHH:mm:ss.fffZ</c> (README 4.4, 5), stored inline.</summary>
[InlineArray(Length)]
internal struct Timestamp
{
    public const int Length = 24;

    private byte element;

    /// <summary>Copies the raw bytes of a timestamp string value.</summary>
    /// <exception cref="FormatException">Not exactly 24 bytes.</exception>
    public static Timestamp FromUtf8(ReadOnlySpan<byte> utf8)
    {
        if (utf8.Length != Length)
        {
            throw new FormatException($"timestamp of {utf8.Length} bytes, expected {Length}");
        }
        var result = default(Timestamp);
        utf8.CopyTo(result);
        return result;
    }

    public override readonly string ToString() => Encoding.ASCII.GetString(this);
}

/// <summary>Node or edge (README 4.5).</summary>
internal enum EntityKind
{
    Node,
    Edge,
}

/// <summary>Fields common to nodes and edges (README 4.5).</summary>
internal abstract class Entity
{
    public Guid Id;

    /// <summary>Interned type string (<see cref="EntityTypes"/>).</summary>
    public string Type = "";

    public int SchemaVersion;

    public Timestamp Created;

    public Timestamp Updated;

    /// <summary>Raw UTF-8 JSON of the <c>attrs</c> object as in the line; <see cref="Attrs.Empty"/> for <c>{}</c>.</summary>
    public byte[] Attrs = global::Attrs.Empty;

    public abstract EntityKind Kind { get; }
}

/// <summary>A node: line keys <c>id</c>, <c>type</c>, <c>schema_version</c>, <c>created</c>, <c>updated</c>,
/// <c>name</c>, <c>description</c> (optional), <c>ref</c> (optional), <c>attrs</c>.</summary>
internal sealed class Node : Entity
{
    public string Name = "";

    /// <summary><c>null</c>: the key is absent.</summary>
    public string? Description;

    /// <summary><c>null</c>: the key is absent.</summary>
    public string? Ref;

    /// <summary>Edges whose <c>src</c> is this node.</summary>
    public EdgeList Out;

    /// <summary>Edges whose <c>dst</c> is this node.</summary>
    public EdgeList In;

    public override EntityKind Kind => EntityKind.Node;
}

/// <summary>An edge: line keys <c>id</c>, <c>type</c>, <c>src</c>, <c>dst</c>, <c>directed</c>,
/// <c>schema_version</c>, <c>created</c>, <c>updated</c>, <c>attrs</c>.</summary>
internal sealed class Edge : Entity
{
    public Guid Src;

    public Guid Dst;

    public bool Directed;

    public override EntityKind Kind => EntityKind.Edge;
}

/// <summary>The shared raw <c>attrs</c> instances.</summary>
internal static class Attrs
{
    /// <summary>The one instance for an empty <c>attrs</c> object <c>{}</c>.</summary>
    public static readonly byte[] Empty = "{}"u8.ToArray();
}

/// <summary>A growable list of edges kept inline in a node (no list object per node).</summary>
internal struct EdgeList
{
    private Edge[]? items;
    private int count;

    public readonly int Count => count;

    public readonly ReadOnlySpan<Edge> AsSpan() => items.AsSpan(0, count);

    public void Add(Edge edge)
    {
        if (items is null)
        {
            items = new Edge[4];
        }
        else if (count == items.Length)
        {
            Array.Resize(ref items, items.Length * 2);
        }
        items[count++] = edge;
    }

    /// <summary>Load, pass 1: counts one more edge to come (before any <see cref="AddReserved"/>).</summary>
    public void Reserve() => count++;

    /// <summary>Load, pass 2: the first call allocates exactly the reserved length, then edges are appended.</summary>
    public void AddReserved(Edge edge)
    {
        if (items is null)
        {
            items = new Edge[count];
            count = 0;
        }
        items[count++] = edge;
    }

    /// <summary>Removes every edge for which <paramref name="remove"/> is true, keeping the order of the others.
    /// One pass over the list, so removing many edges of one node (a shard reload) stays linear.</summary>
    public void RemoveAll(Func<Edge, bool> remove)
    {
        int kept = 0;
        for (int i = 0; i < count; i++)
        {
            if (!remove(items![i]))
            {
                items[kept++] = items[i];
            }
        }
        Array.Clear(items!, kept, count - kept);
        count = kept;
    }
}

/// <summary>Interned type strings (README 4.2): the 14 known types map to one string instance each.</summary>
internal static class EntityTypes
{
    public static readonly string[] NodeTypes = ["email", "person", "document", "thread", "tag", "folder"];

    public static readonly string[] EdgeTypes =
        ["from", "to", "cc", "in_thread", "in_folder", "tagged", "has_attachment", "authored_by"];

    private static readonly (byte[] Utf8, string Name)[] Known =
        [.. NodeTypes.Concat(EdgeTypes).Select(t => (Encoding.ASCII.GetBytes(t), string.Intern(t)))];

    /// <summary>The interned string of a type value; unknown types are interned too (the count check reports them).</summary>
    public static string Intern(ReadOnlySpan<byte> utf8)
    {
        foreach (var (bytes, name) in Known)
        {
            if (utf8.SequenceEqual(bytes))
            {
                return name;
            }
        }
        return string.Intern(Encoding.UTF8.GetString(utf8));
    }
}

/// <summary>Reference equality, hashed by id: the sets of <see cref="Store.ByType"/>.</summary>
internal sealed class EntityIdComparer : IEqualityComparer<Entity>
{
    public static readonly EntityIdComparer Instance = new();

    public bool Equals(Entity? x, Entity? y) => ReferenceEquals(x, y);

    public int GetHashCode(Entity obj) => obj.Id.GetHashCode();
}

/// <summary>One shard file of the known shard file list (README 4.6) and its entities in file order.</summary>
internal sealed class Shard(EntityKind kind, string prefix)
{
    public EntityKind Kind { get; } = kind;

    /// <summary>The first 2 or 3 hex characters of the ids, the file name without <c>.jsonl</c>.</summary>
    public string Prefix { get; } = prefix;

    /// <summary><c>nodes/&lt;prefix&gt;.jsonl</c> or <c>edges/&lt;prefix&gt;.jsonl</c>, relative to the data directory.</summary>
    public string RelativePath { get; } = Store.RelativePath(kind, prefix);

    /// <summary>The entities of the file in line order (all <see cref="Node"/> or all <see cref="Edge"/>).</summary>
    public Entity[] Entities { get; set; } = [];
}

/// <summary>Clock reads of a load (<c>Stopwatch.GetTimestamp()</c>, ns; README 10 M1).</summary>
/// <param name="OpenNs">Before opening the first shard file.</param>
/// <param name="ParsedNs">All lines parsed (parallel: the parent holds all parsed shards).</param>
/// <param name="IndexedNs">The global indexes are built.</param>
internal readonly record struct LoadTiming(long OpenNs, long ParsedNs, long IndexedNs);

/// <summary>The in-memory store (REQ-002, README 10).</summary>
internal sealed class Store
{
    private Store(int shardChars, Shard[] shards, Dictionary<Guid, Entity> byId,
        Dictionary<string, HashSet<Entity>> byType, int nodeCount)
    {
        ShardChars = shardChars;
        Shards = shards;
        ShardsByPath = shards.ToDictionary(s => s.RelativePath, StringComparer.Ordinal);
        ById = byId;
        ByType = byType;
        NodeCount = nodeCount;
        EdgeCount = byId.Count - nodeCount;
    }

    /// <summary>2 or 3 (README 4.1).</summary>
    public int ShardChars { get; }

    /// <summary>The known shard file list (README 4.6): node shards in file-name order, then edge shards.</summary>
    public IReadOnlyList<Shard> Shards { get; }

    /// <summary>Shards by <see cref="Shard.RelativePath"/>.</summary>
    public IReadOnlyDictionary<string, Shard> ShardsByPath { get; }

    /// <summary>Entities by id (nodes and edges share one id space, README 4.4).</summary>
    public Dictionary<Guid, Entity> ById { get; }

    /// <summary>Ids by type: the entities of each type (interned type string as key).</summary>
    public Dictionary<string, HashSet<Entity>> ByType { get; }

    public int NodeCount { get; private set; }

    public int EdgeCount { get; private set; }

    public int EntityCount => ById.Count;

    public static string RelativePath(EntityKind kind, string prefix) =>
        $"{(kind == EntityKind.Node ? "nodes" : "edges")}/{prefix}.jsonl";

    /// <summary>The shard prefix of an id: its first <see cref="ShardChars"/> characters (README 4.6).</summary>
    public string Prefix(Guid id) => id.ToString("D")[..ShardChars];

    public Node? GetNode(Guid id) => ById.TryGetValue(id, out Entity? e) ? e as Node : null;

    public Edge? GetEdge(Guid id) => ById.TryGetValue(id, out Entity? e) ? e as Edge : null;

    /// <summary>The known shard file list of a data directory (README 4.6), taken once: relative paths, node shards
    /// in ordinal file-name order, then edge shards.</summary>
    /// <exception cref="CheckFailedException">A file name is not a shard name of this width.</exception>
    public static List<(EntityKind Kind, string Prefix)> ListShards(string dataDir, int shardChars)
    {
        var result = new List<(EntityKind, string)>();
        foreach (EntityKind kind in (ReadOnlySpan<EntityKind>)[EntityKind.Node, EntityKind.Edge])
        {
            string dir = Path.Combine(dataDir, kind == EntityKind.Node ? "nodes" : "edges");
            var prefixes = Directory.GetFiles(dir, "*.jsonl")
                .Select(Path.GetFileNameWithoutExtension)
                .Select(p => p!)
                .Order(StringComparer.Ordinal)
                .ToList();
            foreach (string prefix in prefixes)
            {
                if (prefix.Length != shardChars || !prefix.All(char.IsAsciiHexDigitLower))
                {
                    throw new CheckFailedException($"load: {RelativePath(kind, prefix)} is not a shard of width {shardChars}");
                }
                result.Add((kind, prefix));
            }
        }
        return result;
    }

    /// <summary>Loads all shards of <paramref name="dataDir"/> (README 10 M1): parse phase, then index phase.</summary>
    /// <param name="parallel">
    /// <c>null</c>: single-threaded (<c>st</c>, every setup load). Else the shards are parsed in parallel with exactly
    /// these options (<c>P</c> workers, REQ-002), and the adjacency of the index phase is built with them too;
    /// the id and type indexes are built by the parent.
    /// </param>
    /// <param name="afterParse">
    /// <c>null</c> for a plain load (M1 and every setup load). Else called once per shard right after the shard is
    /// parsed, with the shard and the bytes of its file, in the parse phase: inside the worker that parsed the shard
    /// in the parallel variants, serially in <c>st</c> (README 10 M1b: per-shard validation). It must be thread-safe
    /// when <paramref name="parallel"/> is set.
    /// </param>
    /// <exception cref="CheckFailedException">A line does not parse, an id is duplicated or an edge end is not a
    /// node.</exception>
    public static Store Load(string dataDir, int shardChars, ParallelOptions? parallel, out LoadTiming timing,
        Action<Shard, byte[]>? afterParse = null)
    {
        var list = ListShards(dataDir, shardChars);
        var shards = new Shard[list.Count];

        // Parse phase: from opening the first file until all lines are parsed (parallel: until the parent holds all).
        long openNs = System.Diagnostics.Stopwatch.GetTimestamp();
        if (parallel is null)
        {
            for (int i = 0; i < shards.Length; i++)
            {
                shards[i] = LoadShard(dataDir, list[i].Kind, list[i].Prefix, afterParse);
            }
        }
        else
        {
            RunParallel(shards.Length, parallel,
                i => shards[i] = LoadShard(dataDir, list[i].Kind, list[i].Prefix, afterParse));
        }
        long parsedNs = System.Diagnostics.Stopwatch.GetTimestamp();

        // Index phase: merge the parsed shards into the global indexes.
        var store = Index(shardChars, shards, parallel);
        long indexedNs = System.Diagnostics.Stopwatch.GetTimestamp();
        timing = new LoadTiming(openNs, parsedNs, indexedNs);
        return store;
    }

    /// <summary>Reads and parses one shard, then runs the per-shard hook (if any) on it.</summary>
    private static Shard LoadShard(string dataDir, EntityKind kind, string prefix, Action<Shard, byte[]>? afterParse)
    {
        if (afterParse is null)
        {
            return ShardParser.Load(dataDir, kind, prefix);
        }
        Shard shard = ShardParser.Load(dataDir, kind, prefix, out byte[] data);
        afterParse(shard, data);
        return shard;
    }

    /// <summary>Builds the global indexes from parsed shards (in known-shard-list order).</summary>
    private static Store Index(int shardChars, Shard[] shards, ParallelOptions? parallel)
    {
        int total = 0;
        var typeCounts = new Dictionary<string, int>(ReferenceEqualityComparer.Instance as IEqualityComparer<string>);
        foreach (Shard shard in shards)
        {
            total += shard.Entities.Length;
            foreach (Entity e in shard.Entities)
            {
                ref int n = ref System.Runtime.InteropServices.CollectionsMarshal.GetValueRefOrAddDefault(
                    typeCounts, e.Type, out _);
                n++;
            }
        }

        var byId = new Dictionary<Guid, Entity>(total);
        var byType = new Dictionary<string, HashSet<Entity>>(StringComparer.Ordinal);
        foreach (var (type, n) in typeCounts)
        {
            byType[type] = new HashSet<Entity>(n, EntityIdComparer.Instance);
        }
        int nodes = 0;
        foreach (Shard shard in shards)
        {
            foreach (Entity e in shard.Entities)
            {
                if (!byId.TryAdd(e.Id, e))
                {
                    throw new CheckFailedException($"load: duplicate id {e.Id} in {shard.RelativePath}");
                }
                byType[e.Type].Add(e);
            }
            if (shard.Kind == EntityKind.Node)
            {
                nodes += shard.Entities.Length;
            }
        }

        // Adjacency: every edge in the outgoing list of its src and the incoming list of its dst, in edge order.
        BuildAdjacency(byId, shards, parallel);
        return new Store(shardChars, shards, byId, byType, nodes);
    }

    /// <summary>Adjacency lists in edge order (edge shards in file-name order, lines in file order), each list
    /// allocated once with its exact length. Step 1, over edge shards: resolve both ends of every edge (read-only
    /// lookups). Step 2, per node partition <c>hash(node id) % P</c> (one partition when single-threaded): count the
    /// degrees of the partition's nodes, then fill their lists, both by scanning all edges in edge order, so the
    /// order is the same in every variant and no node is touched by two workers.</summary>
    /// <param name="parallel"><c>null</c>: single-threaded; else steps 1 and 2 run with exactly these options.</param>
    private static void BuildAdjacency(Dictionary<Guid, Entity> byId, Shard[] shards, ParallelOptions? parallel)
    {
        int p = parallel?.MaxDegreeOfParallelism ?? 1;
        Shard[] edgeShards = [.. shards.Where(s => s.Kind == EntityKind.Edge)];
        var offsets = new int[edgeShards.Length + 1];
        for (int i = 0; i < edgeShards.Length; i++)
        {
            offsets[i + 1] = offsets[i] + edgeShards[i].Entities.Length;
        }
        int n = offsets[^1];
        var edges = new Edge[n];
        var src = new Node[n];
        var dst = new Node[n];
        int[] srcPart = p > 1 ? new int[n] : [];
        int[] dstPart = p > 1 ? new int[n] : [];
        RunOrParallel(edgeShards.Length, parallel, s =>
        {
            Entity[] entities = edgeShards[s].Entities;
            for (int j = 0, i = offsets[s]; j < entities.Length; j++, i++)
            {
                var edge = (Edge)entities[j];
                edges[i] = edge;
                src[i] = End(byId, edge, edge.Src, "src");
                dst[i] = End(byId, edge, edge.Dst, "dst");
                if (p > 1)
                {
                    srcPart[i] = Partition(edge.Src, p);
                    dstPart[i] = Partition(edge.Dst, p);
                }
            }
        });
        RunOrParallel(p, parallel, w =>
        {
            for (int i = 0; i < n; i++)
            {
                if (p == 1 || srcPart[i] == w)
                {
                    src[i].Out.Reserve();
                }
                if (p == 1 || dstPart[i] == w)
                {
                    dst[i].In.Reserve();
                }
            }
            for (int i = 0; i < n; i++)
            {
                if (p == 1 || srcPart[i] == w)
                {
                    src[i].Out.AddReserved(edges[i]);
                }
                if (p == 1 || dstPart[i] == w)
                {
                    dst[i].In.AddReserved(edges[i]);
                }
            }
        });
    }

    /// <summary>A store from shards that are already parsed (M6c-o: the rows of the cache, README 10), in
    /// known-shard-list order (node shards, then edge shards, file-name order); the indexes are built single-threaded
    /// as in a setup load.</summary>
    /// <exception cref="CheckFailedException">An id is duplicated or an edge end is not a node.</exception>
    public static Store FromShards(int shardChars, Shard[] shards) => Index(shardChars, shards, parallel: null);

    /// <summary>The M4b reload of one shard (README 10 M4b; also M4c and M6c-o): reads and parses the shard file of
    /// <paramref name="dataDir"/>, removes the shard's old entities and their adjacency from all indexes and inserts
    /// the new ones. Single-threaded.</summary>
    /// <exception cref="CheckFailedException">The file does not parse, or the new entities break the store
    /// (duplicate id, an edge end that is not a node, a removed node that still has edges).</exception>
    public void ReloadShard(string dataDir, Shard shard)
    {
        byte[] data = File.ReadAllBytes(Path.Combine(dataDir, shard.RelativePath));
        ReplaceEntities(shard, ShardParser.Parse(data, shard.Kind, shard.RelativePath));
    }

    /// <summary>Replaces the entities of <paramref name="shard"/> by <paramref name="fresh"/> in every index.
    /// Node shard: a new node with the id of an old node takes over the old node's adjacency lists (the edges live
    /// in edge shards); an old node without successor must have no edges. Edge shard: the old edges are removed from
    /// the adjacency lists of their ends (one pass per affected list, keeping the order of the other edges), the new
    /// edges are appended to the lists of their ends.</summary>
    public void ReplaceEntities(Shard shard, Entity[] fresh)
    {
        Entity[] old = shard.Entities;
        if (shard.Kind == EntityKind.Node)
        {
            foreach (Entity e in fresh)
            {
                if (ById.TryGetValue(e.Id, out Entity? prev) && prev is Node before && !ReferenceEquals(before, e))
                {
                    var after = (Node)e;
                    after.Out = before.Out;
                    after.In = before.In;
                    before.Out = default;
                    before.In = default;
                }
            }
            foreach (Entity e in old)
            {
                var node = (Node)e;
                if (node.Out.Count + node.In.Count > 0)
                {
                    throw new CheckFailedException(
                        $"reload: {shard.RelativePath}: node {node.Id} was removed but still has edges");
                }
                Remove(e);
            }
            foreach (Entity e in fresh)
            {
                Add(e, shard);
            }
            NodeCount += fresh.Length - old.Length;
        }
        else
        {
            var removed = new HashSet<Edge>(old.Length, ReferenceEqualityComparer.Instance);
            var sources = new HashSet<Node>(ReferenceEqualityComparer.Instance);
            var targets = new HashSet<Node>(ReferenceEqualityComparer.Instance);
            foreach (Entity e in old)
            {
                var edge = (Edge)e;
                removed.Add(edge);
                sources.Add(End(ById, edge, edge.Src, "src"));
                targets.Add(End(ById, edge, edge.Dst, "dst"));
                Remove(e);
            }
            foreach (Node node in sources)
            {
                node.Out.RemoveAll(removed.Contains);
            }
            foreach (Node node in targets)
            {
                node.In.RemoveAll(removed.Contains);
            }
            foreach (Entity e in fresh)
            {
                var edge = (Edge)e;
                Node src = End(ById, edge, edge.Src, "src");
                Node dst = End(ById, edge, edge.Dst, "dst");
                Add(e, shard);
                src.Out.Add(edge);
                dst.In.Add(edge);
            }
            EdgeCount += fresh.Length - old.Length;
        }
        shard.Entities = fresh;
    }

    private void Remove(Entity e)
    {
        ById.Remove(e.Id);
        ByType[e.Type].Remove(e);
    }

    private void Add(Entity e, Shard shard)
    {
        if (!ById.TryAdd(e.Id, e))
        {
            throw new CheckFailedException($"reload: duplicate id {e.Id} in {shard.RelativePath}");
        }
        if (!ByType.TryGetValue(e.Type, out HashSet<Entity>? set))
        {
            set = new HashSet<Entity>(EntityIdComparer.Instance);
            ByType[e.Type] = set;
        }
        set.Add(e);
    }

    private static int Partition(Guid id, int p) => (int)((uint)id.GetHashCode() % (uint)p);

    /// <summary>A loop over <c>0 .. count - 1</c>: sequential without options, else <see cref="RunParallel"/>.</summary>
    private static void RunOrParallel(int count, ParallelOptions? parallel, Action<int> body)
    {
        if (parallel is null)
        {
            for (int i = 0; i < count; i++)
            {
                body(i);
            }
        }
        else
        {
            RunParallel(count, parallel, body);
        }
    }

    /// <summary><c>Parallel.For</c> with the job's options; a <see cref="CheckFailedException"/> of a worker is
    /// rethrown as such.</summary>
    internal static void RunParallel(int count, ParallelOptions parallel, Action<int> body)
    {
        try
        {
            Parallel.For(0, count, parallel, body);
        }
        catch (AggregateException e) when (e.InnerExceptions.FirstOrDefault(x => x is CheckFailedException)
                                                is Exception first)
        {
            throw first;
        }
    }

    private static Node End(Dictionary<Guid, Entity> byId, Edge edge, Guid id, string end) =>
        byId.TryGetValue(id, out Entity? e) && e is Node node
            ? node
            : throw new CheckFailedException($"load: edge {edge.Id}: {end} {id} is not a node");
}

/// <summary>Reads and parses one shard file with <see cref="Utf8JsonReader"/> (README 4.5, 5).</summary>
internal static class ShardParser
{
    private static readonly byte[][] NodeKeys =
    [
        "id"u8.ToArray(), "type"u8.ToArray(), "schema_version"u8.ToArray(), "created"u8.ToArray(),
        "updated"u8.ToArray(), "name"u8.ToArray(), "description"u8.ToArray(), "ref"u8.ToArray(), "attrs"u8.ToArray(),
    ];

    private static readonly byte[][] EdgeKeys =
    [
        "id"u8.ToArray(), "type"u8.ToArray(), "src"u8.ToArray(), "dst"u8.ToArray(), "directed"u8.ToArray(),
        "schema_version"u8.ToArray(), "created"u8.ToArray(), "updated"u8.ToArray(), "attrs"u8.ToArray(),
    ];

    // Bit masks of the required keys (all but description and ref; README 4.5).
    private const int NodeRequired = 0b1_0011_1111;
    private const int EdgeRequired = 0b1_1111_1111;

    /// <summary>Reads <c>&lt;dataDir&gt;/&lt;nodes|edges&gt;/&lt;prefix&gt;.jsonl</c> into a shard.</summary>
    /// <exception cref="CheckFailedException">The file does not follow README 4.5 and 5.</exception>
    public static Shard Load(string dataDir, EntityKind kind, string prefix) =>
        Load(dataDir, kind, prefix, out _);

    /// <summary>As <see cref="Load(string, EntityKind, string)"/>, also returning the bytes of the file (line
    /// <c>i</c> of the file is entity <c>i</c> of the shard).</summary>
    public static Shard Load(string dataDir, EntityKind kind, string prefix, out byte[] data)
    {
        var shard = new Shard(kind, prefix);
        data = File.ReadAllBytes(Path.Combine(dataDir, shard.RelativePath));
        shard.Entities = Parse(data, kind, shard.RelativePath);
        return shard;
    }

    /// <summary>Parses the lines of a shard file; every line, the last included, ends with <c>\n</c>.</summary>
    public static Entity[] Parse(ReadOnlySpan<byte> data, EntityKind kind, string where)
    {
        var entities = new Entity[data.Count((byte)'\n')];
        int start = 0;
        for (int i = 0; i < entities.Length; i++)
        {
            int length = data[start..].IndexOf((byte)'\n');
            try
            {
                entities[i] = kind == EntityKind.Node
                    ? ParseNode(data.Slice(start, length))
                    : ParseEdge(data.Slice(start, length));
            }
            catch (Exception e) when (e is JsonException or FormatException or InvalidOperationException)
            {
                throw new CheckFailedException($"load: {where}:{i + 1}: {e.Message}");
            }
            start += length + 1;
        }
        if (start != data.Length)
        {
            throw new CheckFailedException($"load: {where}: the last line does not end with \\n");
        }
        return entities;
    }

    public static Node ParseNode(ReadOnlySpan<byte> line)
    {
        var node = new Node();
        var r = Begin(line);
        int seen = 0;
        int next = 0;
        while (Key(ref r, NodeKeys, ref next, ref seen) is int k and >= 0)
        {
            switch (k)
            {
                case 0: node.Id = ReadGuid(ref r); break;
                case 1: node.Type = EntityTypes.Intern(Raw(ref r)); break;
                case 2: node.SchemaVersion = r.GetInt32(); break;
                case 3: node.Created = Timestamp.FromUtf8(Raw(ref r)); break;
                case 4: node.Updated = Timestamp.FromUtf8(Raw(ref r)); break;
                case 5: node.Name = ReadString(ref r); break;
                case 6: node.Description = ReadString(ref r); break;
                case 7: node.Ref = ReadString(ref r); break;
                default: node.Attrs = ReadAttrs(ref r, line); break;
            }
        }
        End(ref r, line, seen, NodeRequired);
        return node;
    }

    public static Edge ParseEdge(ReadOnlySpan<byte> line)
    {
        var edge = new Edge();
        var r = Begin(line);
        int seen = 0;
        int next = 0;
        while (Key(ref r, EdgeKeys, ref next, ref seen) is int k and >= 0)
        {
            switch (k)
            {
                case 0: edge.Id = ReadGuid(ref r); break;
                case 1: edge.Type = EntityTypes.Intern(Raw(ref r)); break;
                case 2: edge.Src = ReadGuid(ref r); break;
                case 3: edge.Dst = ReadGuid(ref r); break;
                case 4: edge.Directed = r.GetBoolean(); break;
                case 5: edge.SchemaVersion = r.GetInt32(); break;
                case 6: edge.Created = Timestamp.FromUtf8(Raw(ref r)); break;
                case 7: edge.Updated = Timestamp.FromUtf8(Raw(ref r)); break;
                default: edge.Attrs = ReadAttrs(ref r, line); break;
            }
        }
        End(ref r, line, seen, EdgeRequired);
        return edge;
    }

    private static Utf8JsonReader Begin(ReadOnlySpan<byte> line)
    {
        var r = new Utf8JsonReader(line, isFinalBlock: true, state: default);
        if (!r.Read() || r.TokenType != JsonTokenType.StartObject)
        {
            throw new FormatException("line is not a JSON object");
        }
        return r;
    }

    /// <summary>Reads the next key and moves to its value; -1 at the end of the object. The keys are expected in
    /// their fixed order (fast path), any order is accepted; a repeated or unknown key is an error.</summary>
    private static int Key(ref Utf8JsonReader r, byte[][] keys, ref int next, ref int seen)
    {
        r.Read();
        if (r.TokenType == JsonTokenType.EndObject)
        {
            return -1;
        }
        ReadOnlySpan<byte> name = r.ValueSpan;
        int k = next < keys.Length && name.SequenceEqual(keys[next]) ? next : IndexOf(keys, name);
        if (k < 0 || r.ValueIsEscaped)
        {
            throw new FormatException($"unknown key '{Encoding.UTF8.GetString(name)}'");
        }
        if ((seen & (1 << k)) != 0)
        {
            throw new FormatException($"repeated key '{Encoding.UTF8.GetString(name)}'");
        }
        seen |= 1 << k;
        next = k + 1;
        r.Read();
        return k;
    }

    private static int IndexOf(byte[][] keys, ReadOnlySpan<byte> name)
    {
        for (int i = 0; i < keys.Length; i++)
        {
            if (name.SequenceEqual(keys[i]))
            {
                return i;
            }
        }
        return -1;
    }

    private static void End(ref Utf8JsonReader r, ReadOnlySpan<byte> line, int seen, int required)
    {
        if ((seen & required) != required)
        {
            throw new FormatException("a required key is missing");
        }
        if (r.BytesConsumed != line.Length)
        {
            throw new FormatException("trailing bytes after the JSON object");
        }
    }

    /// <summary>The raw bytes of a string value without escapes (ids, types, timestamps).</summary>
    private static ReadOnlySpan<byte> Raw(ref Utf8JsonReader r)
    {
        if (r.TokenType != JsonTokenType.String || r.ValueIsEscaped)
        {
            throw new FormatException("expected a string without escapes");
        }
        return r.ValueSpan;
    }

    private static Guid ReadGuid(ref Utf8JsonReader r)
    {
        ReadOnlySpan<byte> raw = Raw(ref r);
        return raw.Length == 36 && Utf8Parser.TryParse(raw, out Guid id, out int consumed, 'D') && consumed == 36
            ? id
            : throw new FormatException($"invalid id '{Encoding.UTF8.GetString(raw)}'");
    }

    private static string ReadString(ref Utf8JsonReader r) =>
        r.TokenType == JsonTokenType.String ? r.GetString()! : throw new FormatException("expected a string");

    /// <summary>The raw UTF-8 JSON of the attrs object; the shared instance for <c>{}</c>.</summary>
    private static byte[] ReadAttrs(ref Utf8JsonReader r, ReadOnlySpan<byte> line)
    {
        if (r.TokenType != JsonTokenType.StartObject)
        {
            throw new FormatException("attrs is not an object");
        }
        int start = (int)r.TokenStartIndex;
        r.Skip();
        ReadOnlySpan<byte> raw = line[start..(int)r.BytesConsumed];
        return raw.SequenceEqual(Attrs.Empty) ? Attrs.Empty : raw.ToArray();
    }
}

