// Everything that depends on size and ratio but not on the shard width: the id order, the query start lists and
// the BFS reference counts (README sections 6.3, 6.6), the content write lists (6.4), the schemas (6.1) and the
// invalid-line fixtures (6.2).
namespace GraphMgr.Spike.Generator;

/// <summary>One write-list entry: an entity and the new value of its "updated" field.</summary>
internal readonly record struct WriteEntry(bool IsNode, int Index, long OldMs, long NewMs);

internal sealed class Derived
{
    public const long MinShiftMs = 1_000L, MaxShiftMs = 365 * Model.MsPerDay;

    /// <summary>Content write lists (README 6.4), name and entries; the m6c lists depend on the width.</summary>
    public static readonly (string Name, int Count, bool AllEntities)[] ContentLists =
    [
        ("m3-nofsync", 500, false), ("m3-fsync", 500, false), ("m4b", 100, false), ("m4c", 100, false),
        ("m6w", 500, false), ("m7-1", 1, true), ("m7-100", 100, true), ("m7-10000", 10_000, true),
    ];

    public static readonly string[] Queries = ["neighbours", "hop2", "hop3"];

    public required int[] NodeOrder { get; init; }
    public required int[] EdgeOrder { get; init; }
    public required int[][] StartLists { get; init; }
    public required int[][] Visited { get; init; }
    public required Dictionary<string, WriteEntry[]> Writes { get; init; }
    public required byte[] Fixtures { get; init; }
    public required SortedDictionary<string, byte[]> Schemas { get; init; }

    public static Derived Compute(Model m)
    {
        int[] nodeOrder = SortById(m.NodeId);
        int[] edgeOrder = SortById(m.EdgeId);

        var all = Csr.Build(m, _ => true);
        var social = Csr.Build(m, t => t is EdgeType.From or EdgeType.To or EdgeType.Cc);

        // Start lists (README 6.3).
        var persons = nodeOrder.Where(i => m.NodeTypeOf[i] == (byte)NodeType.Person).ToArray();
        var top = persons.OrderByDescending(all.Degree).ThenBy(i => m.NodeId[i]).Take(10).ToArray();
        int[][] startLists = [Spaced(nodeOrder, 1000, top), Spaced(persons, 500, top), Spaced(persons, 100, top)];

        // Reference visited counts (README 6.6): single-threaded BFS with the M5 query definitions.
        var bfs = new Bfs(m.NodeCount);
        int[][] visited =
        [
            startLists[0].Select(s => bfs.Count(all, s, 1)).ToArray(),
            startLists[1].Select(s => bfs.Count(social, s, 2)).ToArray(),
            startLists[2].Select(s => bfs.Count(social, s, 3)).ToArray(),
        ];

        var writes = new Dictionary<string, WriteEntry[]>();
        foreach (var (name, count, allEntities) in ContentLists)
        {
            writes[name] = ContentWriteList(m, $"{m.Name}/writes/{name}", count, allEntities);
        }

        return new Derived
        {
            NodeOrder = nodeOrder,
            EdgeOrder = edgeOrder,
            StartLists = startLists,
            Visited = visited,
            Writes = writes,
            Fixtures = Fixture.Build(m),
            Schemas = Schema.BuildAll(),
        };
    }

    private static int[] SortById(UInt128[] ids)
    {
        var keys = (UInt128[])ids.Clone();
        var order = new int[ids.Length];
        for (int i = 0; i < order.Length; i++)
        {
            order[i] = i;
        }
        Array.Sort(keys, order);
        return order;
    }

    /// <summary>
    /// With k' = min(k, len): L[floor(i * len / k')] for i = 0..k'-1, then the top persons not yet in the list
    /// (README 6.3). Since k' &lt;= len, the evenly spaced indices are distinct, so no list contains an id twice.
    /// </summary>
    private static int[] Spaced(int[] sorted, int k, int[] top)
    {
        k = Math.Min(k, sorted.Length);
        var result = new List<int>(k + top.Length);
        for (int i = 0; i < k; i++)
        {
            result.Add(sorted[(int)((long)i * sorted.Length / k)]);
        }
        var present = new HashSet<int>(result);
        foreach (int t in top)
        {
            if (present.Add(t))
            {
                result.Add(t);
            }
        }
        if (present.Count != result.Count)
        {
            throw new InvalidOperationException("start list contains a duplicate id");
        }
        return result.ToArray();
    }

    /// <summary>
    /// allEntities = false: alternating node, edge (starting with node), each kind uniform without replacement;
    /// allEntities = true: uniform over all entities (nodes first, then edges, by creation index) without replacement.
    /// </summary>
    private static WriteEntry[] ContentWriteList(Model m, string key, int count, bool allEntities)
    {
        var rng = Rng.Stream(key);
        var usedNodes = new HashSet<int>();
        var usedEdges = new HashSet<int>();
        var result = new WriteEntry[count];
        for (int seq = 0; seq < count; seq++)
        {
            bool isNode;
            int index;
            if (allEntities)
            {
                long e;
                do
                {
                    e = (long)rng.NextBelow((ulong)m.Total);
                }
                while (!(e < m.NodeCount ? usedNodes : usedEdges).Add((int)(e < m.NodeCount ? e : e - m.NodeCount)));
                isNode = e < m.NodeCount;
                index = (int)(isNode ? e : e - m.NodeCount);
            }
            else
            {
                isNode = seq % 2 == 0;
                var used = isNode ? usedNodes : usedEdges;
                int n = isNode ? m.NodeCount : m.EdgeCount;
                do
                {
                    index = rng.NextInt(n);
                }
                while (!used.Add(index));
            }
            result[seq] = NewEntry(m, rng, isNode, index);
        }
        return result;
    }

    public static WriteEntry NewEntry(Model m, Rng rng, bool isNode, int index)
    {
        long old = isNode ? m.Updated[index] : m.Created[m.Src[index]];
        return new WriteEntry(isNode, index, old, old + rng.NextRange(MinShiftMs, MaxShiftMs));
    }
}

/// <summary>Undirected adjacency (both directions of every selected edge) in compressed sparse row form.</summary>
internal sealed class Csr
{
    public required int[] Offset { get; init; }
    public required int[] Target { get; init; }

    public int Degree(int node) => Offset[node + 1] - Offset[node];

    public static Csr Build(Model m, Func<EdgeType, bool> select)
    {
        var offset = new int[m.NodeCount + 1];
        var selected = new bool[m.EdgeCount];
        long count = 0;
        for (int j = 0; j < m.EdgeCount; j++)
        {
            if (select((EdgeType)m.EdgeTypeOf[j]))
            {
                selected[j] = true;
                offset[m.Src[j] + 1]++;
                offset[m.Dst[j] + 1]++;
                count += 2;
            }
        }
        for (int i = 0; i < m.NodeCount; i++)
        {
            offset[i + 1] += offset[i];
        }
        var target = new int[count];
        var cursor = (int[])offset.Clone();
        for (int j = 0; j < m.EdgeCount; j++)
        {
            if (selected[j])
            {
                target[cursor[m.Src[j]]++] = m.Dst[j];
                target[cursor[m.Dst[j]]++] = m.Src[j];
            }
        }
        return new Csr { Offset = offset, Target = target };
    }
}

/// <summary>Breadth-first search counting the distinct nodes at distance 1..depth (start excluded).</summary>
internal sealed class Bfs(int nodes)
{
    private readonly int[] mark = new int[nodes];
    private int generation;

    public int Count(Csr g, int start, int depth)
    {
        generation++;
        mark[start] = generation;
        var frontier = new List<int> { start };
        int visited = 0;
        for (int level = 1; level <= depth && frontier.Count > 0; level++)
        {
            var next = new List<int>();
            foreach (int u in frontier)
            {
                for (int k = g.Offset[u]; k < g.Offset[u + 1]; k++)
                {
                    int v = g.Target[k];
                    if (mark[v] != generation)
                    {
                        mark[v] = generation;
                        next.Add(v);
                    }
                }
            }
            visited += next.Count;
            frontier = next;
        }
        return visited;
    }
}
