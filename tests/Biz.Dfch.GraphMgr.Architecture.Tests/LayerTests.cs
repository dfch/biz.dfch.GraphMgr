// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using ArchUnitNET.xUnitV3;
using Biz.Dfch.GraphMgr.Core;

namespace Biz.Dfch.GraphMgr.Architecture.Tests;

public sealed class LayerTests
{
    [Fact]
    public void CoreDoesNotDependOnRestOrMcpWrappers()
    {
        LayerRules.CoreMustNotDependOnWrappers(typeof(CoreAssembly).Assembly).Check(SolutionArchitecture.Solution);
    }

    [Fact]
    public void RestAndMcpWrappersDependOnCore()
    {
        LayerRules.WrappersMustDependOnCore(typeof(CoreAssembly).Assembly).Check(SolutionArchitecture.Solution);
    }

    [Fact]
    public void SolutionArchitectureContainsCoreAssembly()
    {
        Assert.Contains(
            SolutionArchitecture.Solution.Assemblies,
            assembly => assembly.Name == typeof(CoreAssembly).Assembly.GetName().Name);
    }
}
