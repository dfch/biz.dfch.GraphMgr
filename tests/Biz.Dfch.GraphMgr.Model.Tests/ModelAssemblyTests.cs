// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Reflection;
using System.Runtime.CompilerServices;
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
    public void BuiltInEntitiesAreImmutableAfterConstruction()
    {
        // Copy-on-write (DEC ad34e8d1-ba76-4176-affc-31f843d94961, owner decision of 2027-01-01): every public property
        // of Node and Edge can be set only during construction (init accessor), never afterwards.
        foreach (var type in new[] { typeof(Node), typeof(Edge) })
        {
            foreach (var property in type.GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                var setter = property.SetMethod;
                if (setter is null || !setter.IsPublic)
                {
                    continue;
                }

                var isInitOnly = setter.ReturnParameter.GetRequiredCustomModifiers().Contains(typeof(IsExternalInit));
                Assert.True(isInitOnly, $"{type.Name}.{property.Name} has a public setter that is not init-only.");
            }
        }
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
