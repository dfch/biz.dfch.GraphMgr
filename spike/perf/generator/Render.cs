// Renders entities into ordered JSON objects (spike/perf/README.md section 4.5). Node text comes from a per-node
// content stream seeded with the node's content seed, so a node renders identically wherever it is written.
namespace GraphMgr.Spike.Generator;

internal static class Render
{
    private static readonly string[] Words =
    [
        "about", "account", "agenda", "alpha", "annual", "archive", "audit", "backup", "beta", "board", "budget",
        "build", "call", "change", "check", "client", "cloud", "code", "contract", "cost", "customer", "data",
        "deadline", "delta", "demo", "design", "draft", "early", "event", "final", "finance", "follow", "forecast",
        "gamma", "goal", "graph", "group", "hiring", "idea", "invoice", "issue", "item", "kickoff", "launch", "legal",
        "list", "lunch", "market", "meeting", "memo", "minutes", "model", "monthly", "network", "news", "notes",
        "offer", "office", "order", "outline", "partner", "payment", "plan", "policy", "price", "project", "proposal",
        "quarter", "query", "quote", "release", "renewal", "report", "request", "review", "risk", "roadmap", "sales",
        "schedule", "scope", "server", "service", "status", "storage", "summary", "support", "survey", "sync", "team",
        "test", "ticket", "timeline", "today", "travel", "update", "vendor", "weekly", "workshop", "zone",
    ];

    private static readonly string[] FirstNames =
    [
        "Anna", "Ben", "Carla", "David", "Elena", "Felix", "Greta", "Hugo", "Ines", "Jonas", "Karin", "Luca", "Maria",
        "Nico", "Olivia", "Paul", "Rita", "Simon", "Tanja", "Urs", "Vera", "Walter", "Yara", "Zoe", "Alexander",
        "Beatrice", "Christopher", "Dominique", "Emmanuel", "Franziska",
    ];

    private static readonly string[] LastNames =
    [
        "Meier", "Mueller", "Schmid", "Keller", "Weber", "Huber", "Schneider", "Fischer", "Brunner", "Baumann",
        "Gerber", "Frei", "Moser", "Widmer", "Zimmermann", "Steiner", "Graf", "Wyss", "Roth", "Suter",
        "Lindqvist", "Vanderberg", "Hofstetter", "Castellano", "Rossi", "Bernasconi", "Fontana", "Leclerc",
    ];

    private static readonly string[] ApostropheNames = ["O'Brien", "D'Angelo", "O'Neill", "D'Souza", "L'Eplattenier"];

    private static readonly string[] Flags = ["answered", "flagged", "draft", "forwarded"];

    private static readonly string[] Extensions = ["pdf", "docx", "xlsx", "txt"];

    private static readonly string[] Mimes =
    [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "text/plain",
    ];

    public static JObj Node(Model m, int i)
    {
        var rng = Rng.FromSeed(m.ContentSeed[i]);
        var type = (NodeType)m.NodeTypeOf[i];
        var o = new JObj()
            .Add("id", Fmt.Uuid(m.NodeId[i]))
            .Add("type", Types.NodeNames[(int)type])
            .Add("schema_version", 1L)
            .Add("created", Fmt.Timestamp(m.Created[i]))
            .Add("updated", Fmt.Timestamp(m.Updated[i]));
        switch (type)
        {
            case NodeType.Email:
                o.Add("name", Subject(rng, true));
                if (rng.Percent(50))
                {
                    o.Add("description", Phrase(rng, 30, 100));
                }
                if (rng.Percent(30))
                {
                    o.Add("ref", $"imap://mail.example.org/{Word(rng)}/{rng.NextRange(1, 9_999_999)}");
                }
                var flags = new JArr();
                int flagCount = rng.NextInt(4);
                var chosen = new bool[Flags.Length];
                for (int k = 0; k < flagCount; k++)
                {
                    int f;
                    do
                    {
                        f = rng.NextInt(Flags.Length);
                    }
                    while (chosen[f]);
                    chosen[f] = true;
                }
                for (int f = 0; f < Flags.Length; f++)
                {
                    if (chosen[f])
                    {
                        flags.Add(Flags[f]);
                    }
                }
                o.Add("attrs", new JObj()
                    .Add("message_id", Fmt.HexDigits(rng, 32) + "@mail.example.org")
                    .Add("size", rng.NextRange(1_000, 5_000_000))
                    .Add("seen", rng.Percent(50))
                    .Add("flags", flags));
                break;
            case NodeType.Person:
                string firstName = Pick(rng, FirstNames);
                string lastName = rng.Percent(5) ? Pick(rng, ApostropheNames) : Pick(rng, LastNames);
                o.Add("name", $"{firstName} {lastName}");
                if (rng.Percent(20))
                {
                    o.Add("description", Phrase(rng, 10, 60));
                }
                string mailLast = lastName.Replace("'", "", StringComparison.Ordinal).ToLowerInvariant();
                o.Add("attrs", new JObj()
                    .Add("email", $"{firstName.ToLowerInvariant()}.{mailLast}.{rng.NextInt(1000)}@example.org")
                    .Add("org", Phrase(rng, 3, 30))
                    .Add("phone", $"+41 44 {rng.NextInt(1000):D3} {rng.NextInt(100):D2} {rng.NextInt(100):D2}"));
                break;
            case NodeType.Document:
                string firstWord = rng.Percent(5) ? $"{Word(rng)}+{Word(rng)}" : Word(rng);
                int ext = rng.NextInt(Extensions.Length);
                o.Add("name", $"{firstWord}-{Word(rng)}.{Extensions[ext]}");
                if (rng.Percent(30))
                {
                    o.Add("description", Phrase(rng, 20, 80));
                }
                if (rng.Percent(50))
                {
                    o.Add("ref", "store://attachments/" + Fmt.HexDigits(rng, 16));
                }
                o.Add("attrs", new JObj()
                    .Add("mime", Mimes[ext])
                    .Add("size", rng.NextRange(100, 50_000_000))
                    .Add("sha256", Fmt.HexDigits(rng, 64)));
                break;
            case NodeType.Thread:
                o.Add("name", Subject(rng, false));
                o.Add("attrs", new JObj().Add("last_activity", Fmt.Timestamp(m.Updated[i])));
                break;
            case NodeType.Tag:
                o.Add("name", Word(rng));
                o.Add("attrs", new JObj()
                    .Add("color", "#" + Fmt.HexDigits(rng, 6))
                    .Add("system", rng.Percent(10)));
                break;
            case NodeType.Folder:
                o.Add("name", Word(rng));
                string path = "/" + Word(rng);
                if (rng.Percent(50))
                {
                    path += "/" + Word(rng);
                }
                if (rng.Percent(10))
                {
                    path += "\\" + Word(rng);
                }
                o.Add("attrs", new JObj()
                    .Add("path", path)
                    .Add("unread", rng.NextRange(0, 1_000_000)));
                break;
        }
        return o;
    }

    public static JObj Edge(Model m, int j)
    {
        var type = (EdgeType)m.EdgeTypeOf[j];
        string ts = Fmt.Timestamp(m.Created[m.Src[j]]);
        var attrs = new JObj();
        if (type == EdgeType.Tagged)
        {
            attrs.Add("by", m.EdgeAttr[j] == 0 ? "user" : "rule");
        }
        else if (type == EdgeType.HasAttachment)
        {
            attrs.Add("index", (long)m.EdgeAttr[j]);
        }
        return new JObj()
            .Add("id", Fmt.Uuid(m.EdgeId[j]))
            .Add("type", Types.EdgeNames[(int)type])
            .Add("src", Fmt.Uuid(m.NodeId[m.Src[j]]))
            .Add("dst", Fmt.Uuid(m.NodeId[m.Dst[j]]))
            .Add("directed", true)
            .Add("schema_version", 1L)
            .Add("created", ts)
            .Add("updated", ts)
            .Add("attrs", attrs);
    }

    private static string Pick(Rng rng, string[] items) => items[rng.NextInt(items.Length)];

    private static string Word(Rng rng) => Pick(rng, Words);

    /// <summary>
    /// Words with a total length of min..max (min &lt; max): words are added until a uniform target length is
    /// reached; if the last word overshoots max, it is dropped, or cut at max if the rest would be too short.
    /// </summary>
    private static string Phrase(Rng rng, int min, int max)
    {
        int target = (int)rng.NextRange(min, max);
        var sb = new System.Text.StringBuilder(max + 12);
        int lastStart = 0;
        while (sb.Length < target)
        {
            if (sb.Length > 0)
            {
                sb.Append(' ');
            }
            lastStart = sb.Length;
            sb.Append(Word(rng));
        }
        if (sb.Length <= max)
        {
            return sb.ToString();
        }
        if (lastStart - 1 >= min)
        {
            return sb.ToString(0, lastStart - 1);
        }
        return sb.ToString(0, max).TrimEnd(' ');
    }

    /// <summary>
    /// Subject of 12 to 60 characters. Emails: about 5 % with a quoted word, 5 % with "&lt;draft&gt;", 3 % with " &amp; "
    /// (characters that some JSON encoders escape by default, README section 4.5).
    /// </summary>
    private static string Subject(Rng rng, bool special)
    {
        int r = special ? rng.NextInt(100) : 100;
        string? insert = r < 5 ? $"\"{Word(rng)}\"" : r < 10 ? "<draft>" : r < 13 ? "&" : null;
        if (insert == null)
        {
            return Phrase(rng, 12, 60);
        }
        string baseText = Phrase(rng, Math.Max(12 - insert.Length - 1, 3), 60 - insert.Length - 1);
        var words = baseText.Split(' ').ToList();
        // "&" goes between two words (" & "); the base phrase has at least 10 characters, so at least two words.
        int position = insert == "&" ? 1 + rng.NextInt(words.Count - 1) : rng.NextInt(words.Count + 1);
        words.Insert(position, insert);
        return string.Join(' ', words);
    }
}
