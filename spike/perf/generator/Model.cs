// The entity model of one size and ratio (spike/perf/README.md sections 4.1 to 4.4). It holds the structure only
// (ids, types, timestamps, edge endpoints, a content seed per node); the line text is rendered from it on demand
// (Render.cs), so even s12m stays well below 2 GB. The model does not depend on the shard width.
namespace GraphMgr.Spike.Generator;

internal enum NodeType : byte
{
    Person, Document, Thread, Tag, Folder, Email,
}

internal enum EdgeType : byte
{
    From, To, Cc, InThread, InFolder, Tagged, HasAttachment, AuthoredBy,
}

internal static class Types
{
    /// <summary>Node type names by NodeType value (creation order).</summary>
    public static readonly string[] NodeNames = ["person", "document", "thread", "tag", "folder", "email"];

    public static readonly string[] EdgeNames =
        ["from", "to", "cc", "in_thread", "in_folder", "tagged", "has_attachment", "authored_by"];

    /// <summary>Order of the node types in counts.json, schemas and fixtures (README section 4.5).</summary>
    public static readonly NodeType[] NodeOutputOrder =
        [NodeType.Email, NodeType.Person, NodeType.Document, NodeType.Thread, NodeType.Tag, NodeType.Folder];

    /// <summary>Share of the node count in percent; email takes the remainder (README section 4.2).</summary>
    public static readonly int[] SharePercent = [15, 10, 15, 2, 3, 0];
}

internal sealed class Model
{
    public const long MsPerDay = 86_400_000L;

    /// <summary>2016-01-01T00:00:00.000Z and 2025-12-31T23:59:59.999Z.</summary>
    public const long CreatedMin = 1_451_606_400_000L, CreatedMax = 1_767_225_599_999L;

    public required string Size { get; init; }
    public required int Ratio { get; init; }
    public required long Total { get; init; }
    public required int NodeCount { get; init; }
    public required int EdgeCount { get; init; }

    /// <summary>First node index and count of every NodeType; node indices are in creation order.</summary>
    public required int[] TypeStart { get; init; }
    public required int[] TypeCount { get; init; }

    public required UInt128[] NodeId { get; init; }
    public required byte[] NodeTypeOf { get; init; }
    public required long[] Created { get; init; }
    public required long[] Updated { get; init; }
    public required ulong[] ContentSeed { get; init; }

    public required UInt128[] EdgeId { get; init; }
    public required byte[] EdgeTypeOf { get; init; }
    public required int[] Src { get; init; }
    public required int[] Dst { get; init; }

    /// <summary>tagged: 0 = "user", 1 = "rule"; has_attachment: 0-based index; else unused.</summary>
    public required int[] EdgeAttr { get; init; }

    public string Name => $"{Size}-r{Ratio}";

    public static long SizeValue(string size) => size switch
    {
        "s10k" => 10_000,
        "s100k" => 100_000,
        "s1m" => 1_000_000,
        "s12m" => 12_000_000,
        _ => throw new ArgumentException($"unknown size {size}"),
    };

    public static Model Build(string size, int ratio)
    {
        long total = SizeValue(size);
        int nodes = (int)(total / (1 + ratio));
        int edges = (int)(total - nodes);
        string key = $"{size}-r{ratio}";

        var typeCount = new int[6];
        var typeStart = new int[6];
        int assigned = 0;
        for (int t = 0; t < 5; t++)
        {
            typeCount[t] = (int)((long)nodes * Types.SharePercent[t] / 100);
            assigned += typeCount[t];
        }
        typeCount[(int)NodeType.Email] = nodes - assigned;
        for (int t = 1; t < 6; t++)
        {
            typeStart[t] = typeStart[t - 1] + typeCount[t - 1];
        }

        var nodeType = new byte[nodes];
        for (int t = 0; t < 6; t++)
        {
            nodeType.AsSpan(typeStart[t], typeCount[t]).Fill((byte)t);
        }

        // Node timestamps and content seeds, in creation order.
        var created = new long[nodes];
        var updated = new long[nodes];
        var contentSeed = new ulong[nodes];
        var nodeRng = Rng.Stream(key + "/nodes");
        for (int i = 0; i < nodes; i++)
        {
            created[i] = nodeRng.NextRange(CreatedMin, CreatedMax);
            updated[i] = created[i] + nodeRng.NextRange(0, 30 * MsPerDay);
            contentSeed[i] = nodeRng.Next();
        }

        var (edgeType, src, dst, attr) = BuildEdges(key, edges, typeStart, typeCount);

        // Ids: nodes in creation order, then edges in creation order, from one stream; a collision is redrawn.
        var idRng = Rng.Stream(key + "/ids");
        var seen = new HashSet<UInt128>((int)total);
        var nodeId = new UInt128[nodes];
        var edgeId = new UInt128[edges];
        for (int i = 0; i < nodes; i++)
        {
            nodeId[i] = DrawId(idRng, seen);
        }
        for (int j = 0; j < edges; j++)
        {
            edgeId[j] = DrawId(idRng, seen);
        }

        return new Model
        {
            Size = size,
            Ratio = ratio,
            Total = total,
            NodeCount = nodes,
            EdgeCount = edges,
            TypeStart = typeStart,
            TypeCount = typeCount,
            NodeId = nodeId,
            NodeTypeOf = nodeType,
            Created = created,
            Updated = updated,
            ContentSeed = contentSeed,
            EdgeId = edgeId,
            EdgeTypeOf = edgeType,
            Src = src,
            Dst = dst,
            EdgeAttr = attr,
        };
    }

    /// <summary>Random UUIDv4: version nibble 4, variant bits 10.</summary>
    private static UInt128 DrawId(Rng rng, HashSet<UInt128> seen)
    {
        while (true)
        {
            var v = new UInt128(rng.Next(), rng.Next());
            v = (v & ~(((UInt128)0xf) << 76)) | (((UInt128)4) << 76);
            v = (v & ~(((UInt128)0x3) << 62)) | (((UInt128)0x2) << 62);
            if (seen.Add(v))
            {
                return v;
            }
        }
    }

    /// <summary>
    /// Edges in creation order: per email (in creation order) from, to, in_thread, in_folder, then its variable
    /// edges in draw order; then per document in_folder, authored_by. The variable edges are drawn first (email
    /// uniform, type by weight), then grouped by email, then their dsts are drawn email by email, so that the
    /// distinctness rule of README section 4.3 and the 0-based attachment index are local to one email.
    /// </summary>
    private static (byte[] Type, int[] Src, int[] Dst, int[] Attr) BuildEdges(
        string key, int edges, int[] typeStart, int[] typeCount)
    {
        int emails = typeCount[(int)NodeType.Email];
        int documents = typeCount[(int)NodeType.Document];
        long fixedEdges = 4L * emails + 2L * documents;
        long variable = edges - fixedEdges;
        if (variable < 0)
        {
            throw new InvalidOperationException($"{key}: fewer edges than fixed edges");
        }

        var rng = Rng.Stream(key + "/edges");
        var vEmail = new int[variable];
        var vType = new byte[variable];
        for (long j = 0; j < variable; j++)
        {
            vEmail[j] = rng.NextInt(emails);
            ulong r = rng.NextBelow(100);
            vType[j] = (byte)(r < 45 ? EdgeType.To : r < 75 ? EdgeType.Cc : r < 90 ? EdgeType.Tagged : EdgeType.HasAttachment);
        }

        // Stable counting sort of the variable edges by email.
        var first = new int[emails + 1];
        foreach (int e in vEmail)
        {
            first[e + 1]++;
        }
        for (int e = 0; e < emails; e++)
        {
            first[e + 1] += first[e];
        }
        var order = new int[variable];
        var cursor = (int[])first.Clone();
        for (int j = 0; j < variable; j++)
        {
            order[cursor[vEmail[j]]++] = j;
        }

        var type = new byte[edges];
        var src = new int[edges];
        var dst = new int[edges];
        var attr = new int[edges];
        int n = 0;
        void Add(EdgeType t, int s, int d, int a = 0)
        {
            type[n] = (byte)t;
            src[n] = s;
            dst[n] = d;
            attr[n] = a;
            n++;
        }

        var persons = new Zipf(typeCount[(int)NodeType.Person]);
        var folders = new Zipf(typeCount[(int)NodeType.Folder]);
        var tags = new Zipf(typeCount[(int)NodeType.Tag]);
        int personStart = typeStart[(int)NodeType.Person];
        int folderStart = typeStart[(int)NodeType.Folder];
        int tagStart = typeStart[(int)NodeType.Tag];
        int threadStart = typeStart[(int)NodeType.Thread];
        int documentStart = typeStart[(int)NodeType.Document];
        int threads = typeCount[(int)NodeType.Thread];

        var usedPersons = new List<int>();
        var usedTags = new List<int>();
        var usedDocuments = new List<int>();
        for (int e = 0; e < emails; e++)
        {
            int email = typeStart[(int)NodeType.Email] + e;
            usedPersons.Clear();
            usedTags.Clear();
            usedDocuments.Clear();
            Add(EdgeType.From, email, personStart + Distinct(() => persons.Sample(rng), usedPersons, persons.Count));
            Add(EdgeType.To, email, personStart + Distinct(() => persons.Sample(rng), usedPersons, persons.Count));
            Add(EdgeType.InThread, email, threadStart + rng.NextInt(threads));
            Add(EdgeType.InFolder, email, folderStart + folders.Sample(rng));
            for (int k = first[e]; k < first[e + 1]; k++)
            {
                var t = (EdgeType)vType[order[k]];
                switch (t)
                {
                    case EdgeType.To:
                    case EdgeType.Cc:
                        Add(t, email, personStart + Distinct(() => persons.Sample(rng), usedPersons, persons.Count));
                        break;
                    case EdgeType.Tagged:
                        int tag = tagStart + Distinct(() => tags.Sample(rng), usedTags, tags.Count);
                        Add(t, email, tag, rng.Percent(50) ? 0 : 1);
                        break;
                    default:
                        int index = usedDocuments.Count;
                        int doc = documentStart + Distinct(() => rng.NextInt(documents), usedDocuments, documents);
                        Add(t, email, doc, index);
                        break;
                }
            }
        }
        for (int d = 0; d < documents; d++)
        {
            int document = documentStart + d;
            Add(EdgeType.InFolder, document, folderStart + folders.Sample(rng));
            Add(EdgeType.AuthoredBy, document, personStart + persons.Sample(rng));
        }
        if (n != edges)
        {
            throw new InvalidOperationException($"{key}: built {n} edges, expected {edges}");
        }
        return (type, src, dst, attr);
    }

    /// <summary>Draws until the value is not yet used by this email (a colliding draw is repeated).</summary>
    private static int Distinct(Func<int> draw, List<int> used, int candidates)
    {
        if (used.Count >= candidates)
        {
            throw new InvalidOperationException("no distinct candidate left for an email");
        }
        while (true)
        {
            int v = draw();
            if (!used.Contains(v))
            {
                used.Add(v);
                return v;
            }
        }
    }
}
