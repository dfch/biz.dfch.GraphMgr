// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using Biz.Dfch.GraphMgr.Model.V1;

namespace Biz.Dfch.GraphMgr.Model.Tests;

public sealed class EdgeTests
{
    private static readonly Guid _src = Guid.Parse("0a3f4c2e-9b1d-4e7a-8c55-1f2e3d4c5b6a");
    private static readonly Guid _dst = Guid.Parse("5e6f0000-0000-4000-8000-000000000001");

    [Fact]
    public void EdgeHasSourceAndTargetAndIsDirected()
    {
        var edge = new Edge { Type = typeof(Edge).FullName!, Name = "e1", Src = _src, Dst = _dst };

        Assert.Equal(_src, edge.Src);
        Assert.Equal(_dst, edge.Dst);
        Assert.False(edge is IUndirectedEdge);
    }

    [Fact]
    public void UndirectedEdgeTypeImplementsMarkerAndSubtypesInheritIt()
    {
        var connector = new Connector { Type = "Company.Product.Types.V1.Connector", Name = "c1", Src = _src, Dst = _dst };
        var derived = new DerivedConnector { Type = "Company.Product.Types.V1.DerivedConnector", Name = "c2", Src = _dst, Dst = _src };

        Assert.IsAssignableFrom<IUndirectedEdge>(connector);
        Assert.IsAssignableFrom<IUndirectedEdge>(derived);
        Assert.Empty(typeof(IUndirectedEdge).GetMembers());
    }

    [Fact]
    public void EdgeHasCategoryAndLabels()
    {
        var edge = new Edge
        {
            Type = typeof(Edge).FullName!,
            Name = "e1",
            Src = _src,
            Dst = _dst,
            Category = "infrastructure",
            Labels = ["urgent", "critical"],
            Status = "closed",
        };

        Assert.Equal("infrastructure", edge.Category);
        Assert.Equal(["critical", "urgent"], edge.Labels);
        Assert.Equal("closed", edge.Status);
    }

    [Fact]
    public void SelfLoopIsAllowed()
    {
        var edge = new Edge { Type = typeof(Edge).FullName!, Name = "loop", Src = _src, Dst = _src };

        Assert.Equal(edge.Src, edge.Dst);
    }

    [Fact]
    public void CustomTypeDerivesFromEdge()
    {
        var edge = new RunsOn { Type = "Company.Product.Types.V1.RunsOn", Name = "r1", Src = _src, Dst = _dst, Weight = 2 };

        Assert.IsAssignableFrom<Edge>(edge);
    }

    private sealed class RunsOn : Edge
    {
        public int Weight { get; init; }
    }

    private class Connector : Edge, IUndirectedEdge
    {
    }

    private sealed class DerivedConnector : Connector
    {
    }
}
