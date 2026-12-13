// Invalid-line fixtures (README section 6.2): one valid control line per node and edge type, then the invalid
// cases, each a mutation of a generated entity (the first entity of the type in creation order).
namespace GraphMgr.Spike.Generator;

internal static class Fixture
{
    public static byte[] Build(Model m)
    {
        JObj NodeOf(NodeType t) => Render.Node(m, m.TypeStart[(int)t]);
        JObj EdgeOf(EdgeType t) => Render.Edge(m, Array.IndexOf(m.EdgeTypeOf, (byte)t));

        var buf = new ByteBuf();
        void Case(string name, string kind, string schema, bool valid, JObj entity)
        {
            Json.Write(buf, new JObj()
                .Add("case", name)
                .Add("kind", kind)
                .Add("schema", schema)
                .Add("expected", valid ? "valid" : "invalid")
                .Add("entity", entity));
            buf.Append((byte)'\n');
        }

        foreach (var t in Types.NodeOutputOrder)
        {
            string name = Types.NodeNames[(int)t];
            Case($"node-{name}-valid", "node", name, true, NodeOf(t));
        }
        for (int t = 0; t < Types.EdgeNames.Length; t++)
        {
            string name = Types.EdgeNames[t];
            Case($"edge-{name}-valid", "edge", name, true, EdgeOf((EdgeType)t));
        }

        // Wrong JSON type.
        var e = NodeOf(NodeType.Person);
        e["schema_version"] = "1";
        Case("node-person-schema-version-string", "node", "person", false, e);
        e = EdgeOf(EdgeType.From);
        e["directed"] = "true";
        Case("edge-from-directed-string", "edge", "from", false, e);
        e = NodeOf(NodeType.Email);
        var attrs = (JObj)e["attrs"]!;
        attrs["size"] = attrs["size"]!.ToString();
        Case("node-email-attrs-size-string", "node", "email", false, e);

        // Missing required field.
        e = NodeOf(NodeType.Email);
        e.Remove("name");
        Case("node-email-missing-name", "node", "email", false, e);
        e = EdgeOf(EdgeType.To);
        e.Remove("dst");
        Case("edge-to-missing-dst", "edge", "to", false, e);
        e = NodeOf(NodeType.Document);
        ((JObj)e["attrs"]!).Remove("sha256");
        Case("node-document-attrs-missing-sha256", "node", "document", false, e);

        // Invalid enum value.
        e = NodeOf(NodeType.Email);
        e["type"] = "e-mail";
        Case("node-email-type-enum", "node", "email", false, e);
        e = NodeOf(NodeType.Email);
        ((JObj)e["attrs"]!)["flags"] = new JArr(["deleted"]);
        Case("node-email-flag-enum", "node", "email", false, e);

        // Pattern violation.
        e = NodeOf(NodeType.Person);
        e["id"] = ((string)e["id"]!).ToUpperInvariant();
        Case("node-person-id-uppercase", "node", "person", false, e);
        e = NodeOf(NodeType.Thread);
        e["created"] = ((string)e["created"]!)[..19] + "Z";
        Case("node-thread-created-without-ms", "node", "thread", false, e);
        e = NodeOf(NodeType.Email);
        ((JObj)e["attrs"]!)["message_id"] = "not-a-message-id@mail.example.org";
        Case("node-email-message-id-pattern", "node", "email", false, e);

        // Unknown property.
        e = NodeOf(NodeType.Tag);
        e.Add("extra", "x");
        Case("node-tag-unknown-property", "node", "tag", false, e);
        e = NodeOf(NodeType.Folder);
        ((JObj)e["attrs"]!).Add("extra", 1L);
        Case("node-folder-attrs-unknown-property", "node", "folder", false, e);
        e = EdgeOf(EdgeType.Tagged);
        e.Add("weight", 1L);
        Case("edge-tagged-unknown-property", "edge", "tagged", false, e);

        // Optional key written as null.
        e = NodeOf(NodeType.Email);
        if (e.IndexOf("description") >= 0)
        {
            e["description"] = null;
        }
        else
        {
            e.InsertAfter("name", "description", null);
        }
        Case("node-email-description-null", "node", "email", false, e);

        // maximum exceeded.
        e = NodeOf(NodeType.Document);
        ((JObj)e["attrs"]!)["size"] = 50_000_001L;
        Case("node-document-size-maximum", "node", "document", false, e);
        e = EdgeOf(EdgeType.HasAttachment);
        ((JObj)e["attrs"]!)["index"] = 1_001L;
        Case("edge-has-attachment-index-maximum", "edge", "has_attachment", false, e);

        // Empty name.
        e = NodeOf(NodeType.Tag);
        e["name"] = "";
        Case("node-tag-name-empty", "node", "tag", false, e);

        return buf.ToArray();
    }
}
