// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using Biz.Dfch.GraphMgr.Model.V1;

namespace Biz.Dfch.GraphMgr.Model.Tests;

public sealed class ModelAssemblyTests
{
    [Fact]
    public void BuiltInTypesResideInModelAssemblyAndVersionedNamespace()
    {
        var types = new[]
        {
            typeof(IEntity), typeof(INode), typeof(IEdge), typeof(IUndirectedEdge), typeof(Entity), typeof(Node),
            typeof(Edge),
        };
        foreach (var type in types)
        {
            Assert.Equal("Biz.Dfch.GraphMgr.Model.V1", type.Namespace);
            Assert.Equal("Biz.Dfch.GraphMgr.Model", type.Assembly.GetName().Name);
        }
    }

    [Fact]
    public void BuiltInTypeStringsCarryTheVersionAsLastNamespaceSegment()
    {
        Assert.Equal("Biz.Dfch.GraphMgr.Model.V1.Node", typeof(Node).FullName);
        Assert.Equal("Biz.Dfch.GraphMgr.Model.V1.Edge", typeof(Edge).FullName);
    }

    [Fact]
    public void HelpersResideInUnversionedModelNamespace()
    {
        Assert.Equal("Biz.Dfch.GraphMgr.Model", typeof(Categories).Namespace);
        Assert.Equal("Biz.Dfch.GraphMgr.Model", typeof(EntityValues).Namespace);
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
