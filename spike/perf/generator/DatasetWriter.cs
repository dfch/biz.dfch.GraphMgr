// Writes one dataset directory (README section 6) into <data>/<dataset>.partial/ and renames it when complete.
namespace GraphMgr.Spike.Generator;

internal sealed class DatasetWriter
{
    private readonly Model m;
    private readonly Derived d;
    private readonly int chars;
    private readonly string dir;
    private readonly List<(string Path, long Bytes, long Lines)> files = [];

    /// <summary>Shard path and the range [start, start + count) of the sorted entity order it holds.</summary>
    private readonly List<(string Path, int Start, int Count)> nodeShards = [], edgeShards = [];

    private DatasetWriter(Model m, Derived d, int chars, string dir)
    {
        this.m = m;
        this.d = d;
        this.chars = chars;
        this.dir = dir;
    }

    public static string DatasetName(string size, int ratio, int chars) => $"{size}-r{ratio}-c{chars}";

    public static void Write(string dataDir, Model m, Derived d, int chars)
    {
        string final = Path.Combine(dataDir, DatasetName(m.Size, m.Ratio, chars));
        string partial = final + ".partial";
        if (Directory.Exists(partial))
        {
            Directory.Delete(partial, true);
        }
        Directory.CreateDirectory(partial);
        new DatasetWriter(m, d, chars, partial).WriteAll();
        Directory.Move(partial, final);
    }

    private void WriteAll()
    {
        long nodeBytes = WriteShards("nodes", d.NodeOrder, m.NodeId, i => Render.Node(m, i), nodeShards);
        long edgeBytes = WriteShards("edges", d.EdgeOrder, m.EdgeId, j => Render.Edge(m, j), edgeShards);

        foreach (var (path, content) in d.Schemas)
        {
            WriteFile(path, content);
        }
        WriteFile("fixtures/invalid-lines.jsonl", d.Fixtures);

        for (int q = 0; q < Derived.Queries.Length; q++)
        {
            var buf = new ByteBuf();
            foreach (int s in d.StartLists[q])
            {
                buf.Append(Fmt.Uuid(m.NodeId[s]));
                buf.Append((byte)'\n');
            }
            WriteFile($"start/{Derived.Queries[q]}.txt", buf.ToArray());
        }

        foreach (var (name, _, _) in Derived.ContentLists)
        {
            WriteFile($"writes/{name}.jsonl", WriteList(d.Writes[name]));
        }
        foreach (int count in new[] { 1, 10, 100 })
        {
            WriteFile($"writes/m6c-{count}.jsonl", WriteList(ShardWriteList(count)));
        }

        WriteFile("samples/byte-identity.txt", Samples());

        var visited = new ByteBuf();
        for (int q = 0; q < Derived.Queries.Length; q++)
        {
            for (int k = 0; k < d.StartLists[q].Length; k++)
            {
                Json.Write(visited, new JObj()
                    .Add("start_id", Fmt.Uuid(m.NodeId[d.StartLists[q][k]]))
                    .Add("query", Derived.Queries[q])
                    .Add("visited", (long)d.Visited[q][k]));
                visited.Append((byte)'\n');
            }
        }
        WriteFile("expected/visited.jsonl", visited.ToArray());

        var nodeTypes = new JObj();
        foreach (var t in Types.NodeOutputOrder)
        {
            nodeTypes.Add(Types.NodeNames[(int)t], (long)m.TypeCount[(int)t]);
        }
        var edgeCounts = new long[Types.EdgeNames.Length];
        foreach (byte t in m.EdgeTypeOf)
        {
            edgeCounts[t]++;
        }
        var edgeTypes = new JObj();
        for (int t = 0; t < edgeCounts.Length; t++)
        {
            edgeTypes.Add(Types.EdgeNames[t], edgeCounts[t]);
        }
        WriteFile("expected/counts.json", Json.Line(new JObj()
            .Add("size", m.Size)
            .Add("ratio", (long)m.Ratio)
            .Add("shard_chars", (long)chars)
            .Add("seed", (long)Rng.Seed)
            .Add("entities", m.Total)
            .Add("nodes", (long)m.NodeCount)
            .Add("edges", (long)m.EdgeCount)
            .Add("node_types", nodeTypes)
            .Add("edge_types", edgeTypes)
            .Add("node_shards", (long)nodeShards.Count)
            .Add("edge_shards", (long)edgeShards.Count)
            .Add("node_bytes", nodeBytes)
            .Add("edge_bytes", edgeBytes)));

        var list = new JArr();
        foreach (var (path, bytes, lines) in files.OrderBy(f => f.Path, StringComparer.Ordinal))
        {
            list.Add(new JObj().Add("path", path).Add("bytes", bytes).Add("lines", lines));
        }
        File.WriteAllBytes(Path.Combine(dir, "manifest.json"), Json.Line(new JObj()
            .Add("generator", "spike-generator")
            .Add("seed", (long)Rng.Seed)
            .Add("size", m.Size)
            .Add("ratio", (long)m.Ratio)
            .Add("shard_chars", (long)chars)
            .Add("files", list)));
    }

    /// <summary>Writes the entities in id order into one file per prefix; returns the total bytes.</summary>
    private long WriteShards(string kind, int[] order, UInt128[] ids, Func<int, JObj> render,
        List<(string Path, int Start, int Count)> shards)
    {
        Directory.CreateDirectory(Path.Combine(dir, kind));
        var buf = new ByteBuf();
        FileStream? stream = null;
        string? path = null;
        int start = 0;
        long bytes = 0, total = 0;
        void Close(int end)
        {
            if (stream == null)
            {
                return;
            }
            stream.Dispose();
            files.Add((path!, bytes, end - start));
            shards.Add((path!, start, end - start));
            total += bytes;
        }
        for (int k = 0; k < order.Length; k++)
        {
            int i = order[k];
            string p = $"{kind}/{Fmt.Prefix(ids[i], chars)}.jsonl";
            if (p != path)
            {
                Close(k);
                path = p;
                start = k;
                bytes = 0;
                stream = new FileStream(Path.Combine(dir, p), FileMode.CreateNew, FileAccess.Write, FileShare.None, 1 << 16);
            }
            buf.Clear();
            Json.Write(buf, render(i));
            buf.Append((byte)'\n');
            stream!.Write(buf.Span);
            bytes += buf.Length;
        }
        Close(order.Length);
        return total;
    }

    private void WriteFile(string relative, byte[] content)
    {
        string full = Path.Combine(dir, relative);
        Directory.CreateDirectory(Path.GetDirectoryName(full)!);
        File.WriteAllBytes(full, content);
        files.Add((relative, content.Length, content.Count(b => b == (byte)'\n')));
    }

    private string ShardOf(bool isNode, int index) =>
        isNode
            ? $"nodes/{Fmt.Prefix(m.NodeId[index], chars)}.jsonl"
            : $"edges/{Fmt.Prefix(m.EdgeId[index], chars)}.jsonl";

    private byte[] WriteList(WriteEntry[] entries)
    {
        var buf = new ByteBuf();
        for (int seq = 0; seq < entries.Length; seq++)
        {
            var e = entries[seq];
            Json.Write(buf, new JObj()
                .Add("seq", (long)seq)
                .Add("kind", e.IsNode ? "node" : "edge")
                .Add("id", Fmt.Uuid(e.IsNode ? m.NodeId[e.Index] : m.EdgeId[e.Index]))
                .Add("shard", ShardOf(e.IsNode, e.Index))
                .Add("field", "updated")
                .Add("old", Fmt.Timestamp(e.OldMs))
                .Add("new", Fmt.Timestamp(e.NewMs)));
            buf.Append((byte)'\n');
        }
        return buf.ToArray();
    }

    /// <summary>All shard files in path order: edges/... before nodes/... (ordinal).</summary>
    private List<(string Path, int Start, int Count, bool IsNode)> AllShards() =>
        edgeShards.Select(s => (s.Path, s.Start, s.Count, false))
            .Concat(nodeShards.Select(s => (s.Path, s.Start, s.Count, true)))
            .ToList();

    /// <summary>M6c lists: that many distinct shard files, uniform over all shards; one uniform entity per shard.</summary>
    private WriteEntry[] ShardWriteList(int count)
    {
        var rng = Rng.Stream($"{m.Name}-c{chars}/writes/m6c-{count}");
        var shards = AllShards();
        var used = new HashSet<int>();
        var result = new WriteEntry[count];
        for (int k = 0; k < count; k++)
        {
            int s;
            do
            {
                s = rng.NextInt(shards.Count);
            }
            while (!used.Add(s));
            var shard = shards[s];
            int position = shard.Start + rng.NextInt(shard.Count);
            int index = shard.IsNode ? d.NodeOrder[position] : d.EdgeOrder[position];
            result[k] = Derived.NewEntry(m, rng, shard.IsNode, index);
        }
        return result;
    }

    /// <summary>s10k and s100k: every shard; s1m and s12m: 32 node and 32 edge shards, seeded; sorted.</summary>
    private byte[] Samples()
    {
        List<string> paths;
        if (m.Size is "s10k" or "s100k")
        {
            paths = AllShards().Select(s => s.Path).ToList();
        }
        else
        {
            var rng = Rng.Stream($"{m.Name}-c{chars}/samples");
            paths = [.. Pick(rng, nodeShards, 32), .. Pick(rng, edgeShards, 32)];
        }
        paths.Sort(StringComparer.Ordinal);
        var buf = new ByteBuf();
        foreach (string p in paths)
        {
            buf.Append(p);
            buf.Append((byte)'\n');
        }
        return buf.ToArray();
    }

    private static IEnumerable<string> Pick(Rng rng, List<(string Path, int Start, int Count)> shards, int count)
    {
        var used = new HashSet<int>();
        while (used.Count < count)
        {
            used.Add(rng.NextInt(shards.Count));
        }
        return used.Select(i => shards[i].Path);
    }
}
