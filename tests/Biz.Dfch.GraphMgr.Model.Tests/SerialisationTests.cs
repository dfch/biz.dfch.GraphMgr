// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Text.Json;

namespace Biz.Dfch.GraphMgr.Model.Tests;

/// <summary>
/// Shows what System.Text.Json writes with camelCase keys and otherwise default options: flat, core attributes first
/// in the pinned order, no ETag (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, questions 7.0010 and 7.0020).
/// </summary>
/// <remarks>
/// This is not yet the stored line: the core library also omits the core attributes that have their default value
/// (<c>description</c>, <c>category</c> <c>none</c>, <c>status</c>, <c>labels</c>, <c>files</c>, <c>directed</c>
/// <c>true</c>), writes timestamps with <c>Z</c> and three millisecond digits, and rejects <c>null</c> (question
/// 7.0020). With default options every key is written, which is what these tests show.
/// </remarks>
public sealed class SerialisationTests
{
    private static readonly JsonSerializerOptions _options = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };

    [Fact]
    public void NodeLineIsFlatWithCoreAttributesInPinnedOrder()
    {
        var machine = new Machine
        {
            Id = Guid.Parse("0a3f4c2e-9b1d-4e7a-8c55-1f2e3d4c5b6a"),
            Type = "Company.Product.Types.V1_0_0.Machine",
            Name = "m1",
            Hostname = "host1",
            ETag = "0123456789abcdef",
        };

        var keys = PropertyNames(JsonSerializer.Serialize(machine, _options));

        Assert.Equal(
            ["id", "type", "name", "description", "category", "status", "labels", "files", "created", "updated", "hostname"],
            keys);
    }

    [Fact]
    public void EdgeLineHasEndpointsAfterLabels()
    {
        var edge = new Edge { Type = typeof(Edge).FullName!, Name = "e1", Src = Guid.NewGuid(), Dst = Guid.NewGuid() };

        var keys = PropertyNames(JsonSerializer.Serialize(edge, _options));

        Assert.Equal(
            ["id", "type", "name", "description", "category", "status", "labels", "src", "dst", "directed", "created", "updated"],
            keys);
    }

    [Fact]
    public void DefaultSerialiserWritesOffsetNotZ()
    {
        // Records the behaviour the core library must override with a converter: the decided form ends in "Z".
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Created = new DateTimeOffset(2026, 12, 28, 21, 44, 1, 123, TimeSpan.Zero) };

        using var document = JsonDocument.Parse(JsonSerializer.Serialize(node, _options));

        Assert.Equal("2026-12-28T21:44:01.123+00:00", document.RootElement.GetProperty("created").GetString());
    }

    [Fact]
    public void ReservedNamesContainEveryCoreAttribute()
    {
        IReadOnlySet<string> reserved = EntityValues.ReservedNames;

        foreach (var name in new[] { "id", "type", "name", "description", "category", "status", "labels", "files", "src", "dst", "directed", "created", "updated", "etag" })
        {
            Assert.Contains(name, reserved);
        }

        Assert.Contains("Name", reserved);
        Assert.DoesNotContain("hostname", reserved);
    }

    private static string[] PropertyNames(string json)
    {
        using var document = JsonDocument.Parse(json);
        return [.. document.RootElement.EnumerateObject().Select(property => property.Name)];
    }

    private sealed class Machine : Node
    {
        public string? Hostname { get; set; }
    }
}
