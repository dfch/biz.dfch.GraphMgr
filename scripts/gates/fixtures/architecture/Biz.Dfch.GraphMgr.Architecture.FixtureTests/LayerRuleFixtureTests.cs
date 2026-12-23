// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using ArchUnitNET.xUnitV3;
using Biz.Dfch.GraphMgr.Architecture.Tests;
using Biz.Dfch.GraphMgr.Core;
using Biz.Dfch.GraphMgr.Core.Fixture;

namespace Biz.Dfch.GraphMgr.Architecture.FixtureTests;

/// <summary>
/// The layer rule of REQ-002 fails on the bad fixture and passes on the core library (feat-25-ci-foundation,
/// ACC-003). Each architecture is built from one assembly only, with <see cref="SolutionArchitecture.Load"/>.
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
}
