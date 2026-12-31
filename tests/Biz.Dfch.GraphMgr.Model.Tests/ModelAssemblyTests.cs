// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Model.Tests;

public sealed class ModelAssemblyTests
{
    [Fact]
    public void BuiltInTypesResideInModelAssemblyAndNamespace()
    {
        foreach (var type in new[] { typeof(IEntity), typeof(INode), typeof(IEdge), typeof(Node), typeof(Edge) })
        {
            Assert.Equal("Biz.Dfch.GraphMgr.Model", type.Namespace);
            Assert.Equal("Biz.Dfch.GraphMgr.Model", type.Assembly.GetName().Name);
        }
    }

    [Fact]
    public void NodeAndEdgeAreNotAbstract()
    {
        Assert.False(typeof(Node).IsAbstract);
        Assert.False(typeof(Edge).IsAbstract);
    }

    [Fact]
    public void AssemblyReferencesOnlyTheBaseClassLibrary()
    {
        var references = typeof(Node).Assembly.GetReferencedAssemblies();

        Assert.All(
            references,
            reference => Assert.True(
                reference.Name is "netstandard" || reference.Name!.StartsWith("System.", StringComparison.Ordinal),
                $"unexpected reference {reference.Name}"));
    }
}
