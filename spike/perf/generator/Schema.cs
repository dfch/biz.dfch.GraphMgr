// JSON Schemas per node and edge type (README section 6.1, REQ-004), in two copies that differ only in "$schema".
// Keywords: type, properties, required, enum, pattern, additionalProperties, minLength, maximum, items (single
// schema). Patterns: anchors, ASCII classes, literals, {n} / {n,m}; a literal dot is "[.]".
namespace GraphMgr.Spike.Generator;

internal static class Schema
{
    public const string UuidPattern = "^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$";
    public const string TimestampPattern = "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$";

    public static readonly (string Dir, string Uri)[] Drafts =
    [
        ("draft-07", "http://json-schema.org/draft-07/schema#"),
        ("draft-2020-12", "https://json-schema.org/draft/2020-12/schema"),
    ];

    /// <summary>All schema files, keyed by their path relative to the dataset directory.</summary>
    public static SortedDictionary<string, byte[]> BuildAll()
    {
        var result = new SortedDictionary<string, byte[]>(StringComparer.Ordinal);
        foreach (var (dir, uri) in Drafts)
        {
            foreach (var type in Types.NodeOutputOrder)
            {
                string name = Types.NodeNames[(int)type];
                result[$"schemas/{dir}/node/{name}.json"] = Json.Line(Node(uri, type));
            }
            for (int t = 0; t < Types.EdgeNames.Length; t++)
            {
                result[$"schemas/{dir}/edge/{Types.EdgeNames[t]}.json"] = Json.Line(Edge(uri, (EdgeType)t));
            }
        }
        return result;
    }

    private static JObj Str() => new JObj().Add("type", "string").Add("minLength", 1L);

    private static JObj Pattern(string pattern) => new JObj().Add("type", "string").Add("pattern", pattern);

    private static JObj Int(long maximum) => new JObj().Add("type", "integer").Add("maximum", maximum);

    private static JObj Bool() => new JObj().Add("type", "boolean");

    private static JObj Enum(params string[] values) =>
        new JObj().Add("type", "string").Add("enum", new JArr(values));

    /// <summary>An object schema; every listed property is required unless named in optional.</summary>
    private static JObj Obj(JObj properties, params string[] optional)
    {
        var o = new JObj().Add("type", "object").Add("additionalProperties", false);
        var required = new JArr(properties.Where(p => !optional.Contains(p.Key)).Select(p => (object?)p.Key));
        if (properties.Count > 0)
        {
            o.Add("required", required).Add("properties", properties);
        }
        return o;
    }

    private static JObj Root(string uri, JObj obj)
    {
        var root = new JObj().Add("$schema", uri);
        root.AddRange(obj);
        return root;
    }

    private static JObj Node(string uri, NodeType type)
    {
        string name = Types.NodeNames[(int)type];
        var p = new JObj()
            .Add("id", Pattern(UuidPattern))
            .Add("type", Enum(name))
            .Add("schema_version", new JObj().Add("type", "integer").Add("enum", new JArr([1L])))
            .Add("created", Pattern(TimestampPattern))
            .Add("updated", Pattern(TimestampPattern))
            .Add("name", Str());
        if (type is NodeType.Email or NodeType.Person or NodeType.Document)
        {
            p.Add("description", Str());
        }
        if (type is NodeType.Email or NodeType.Document)
        {
            p.Add("ref", Str());
        }
        var attrs = type switch
        {
            NodeType.Email => new JObj()
                .Add("message_id", Pattern("^[0-9a-f]{32}@mail[.]example[.]org$"))
                .Add("size", Int(5_000_000))
                .Add("seen", Bool())
                .Add("flags", new JObj().Add("type", "array").Add("items", Enum("answered", "flagged", "draft", "forwarded"))),
            NodeType.Person => new JObj().Add("email", Str()).Add("org", Str()).Add("phone", Str()),
            NodeType.Document => new JObj()
                .Add("mime", Enum(
                    "application/pdf",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "text/plain"))
                .Add("size", Int(50_000_000))
                .Add("sha256", Pattern("^[0-9a-f]{64}$")),
            NodeType.Thread => new JObj().Add("last_activity", Pattern(TimestampPattern)),
            NodeType.Tag => new JObj().Add("color", Pattern("^#[0-9a-f]{6}$")).Add("system", Bool()),
            _ => new JObj().Add("path", Str()).Add("unread", Int(1_000_000)),
        };
        p.Add("attrs", Obj(attrs));
        return Root(uri, Obj(p, "description", "ref"));
    }

    private static JObj Edge(string uri, EdgeType type)
    {
        var attrs = type switch
        {
            EdgeType.Tagged => new JObj().Add("by", Enum("user", "rule")),
            EdgeType.HasAttachment => new JObj().Add("index", Int(1_000)),
            _ => new JObj(),
        };
        var p = new JObj()
            .Add("id", Pattern(UuidPattern))
            .Add("type", Enum(Types.EdgeNames[(int)type]))
            .Add("src", Pattern(UuidPattern))
            .Add("dst", Pattern(UuidPattern))
            .Add("directed", Bool())
            .Add("schema_version", new JObj().Add("type", "integer").Add("enum", new JArr([1L])))
            .Add("created", Pattern(TimestampPattern))
            .Add("updated", Pattern(TimestampPattern))
            .Add("attrs", Obj(attrs));
        return Root(uri, Obj(p));
    }
}
