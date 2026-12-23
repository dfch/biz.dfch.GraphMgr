// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using ArchUnitNET.xUnitV3;
using Biz.Dfch.GraphMgr.Architecture.Tests;
using Biz.Dfch.GraphMgr.Core;
using Biz.Dfch.GraphMgr.Core.Fixture;
using Biz.Dfch.GraphMgr.Mcp.Fixture;

namespace Biz.Dfch.GraphMgr.Architecture.FixtureTests;

/// <summary>
/// The layer rules of REQ-002 fail on the bad fixture and pass on the core library (feat-25-ci-foundation,
/// ACC-003). Each architecture is built only from the given assemblies, with <see cref="SolutionArchitecture.Load"/>.
/// </summary>
public sealed class LayerRuleFixtureTests
{
    [Fact]
    public void CoreMustNotDependOnWrappersFailsOnBadFixture()
    {
        var assembly = typeof(CoreUsesWrapper).Assembly;
        var architecture = SolutionArchitecture.Load(assembly);

        var exception = Assert.Throws<FailedArchRuleException>(
            () => LayerRules.CoreMustNotDependOnWrappers(assembly).Check(architecture));

        Assert.Contains(typeof(CoreUsesWrapper).FullName!, exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void CoreMustNotDependOnWrappersPassesOnCoreLibrary()
    {
        var assembly = typeof(CoreAssembly).Assembly;

        LayerRules.CoreMustNotDependOnWrappers(assembly).Check(SolutionArchitecture.Load(assembly));
    }

    [Fact]
    public void WrappersMustDependOnCoreFailsOnBadFixture()
    {
        var core = typeof(CoreAssembly).Assembly;
        var architecture = SolutionArchitecture.Load(typeof(McpToolWithoutCore).Assembly, core);

        var exception = Assert.Throws<FailedArchRuleException>(
            () => LayerRules.WrappersMustDependOnCore(core).Check(architecture));

        Assert.Contains(typeof(McpToolWithoutCore).FullName!, exception.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void WrappersMustDependOnCorePassesWithoutWrappers()
    {
        var core = typeof(CoreAssembly).Assembly;

        LayerRules.WrappersMustDependOnCore(core).Check(SolutionArchitecture.Load(core));
    }
}
