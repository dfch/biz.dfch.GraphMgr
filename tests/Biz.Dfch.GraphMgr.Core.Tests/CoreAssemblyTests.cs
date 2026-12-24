// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Core.Tests;

public sealed class CoreAssemblyTests
{
    [Fact]
    public void MarkerTypeResidesInCoreNamespace()
    {
        Assert.Equal("Biz.Dfch.GraphMgr.Core", typeof(CoreAssembly).Namespace);
    }

    [Fact]
    public void MarkerTypeResidesInCoreAssembly()
    {
        Assert.Equal("Biz.Dfch.GraphMgr.Core", typeof(CoreAssembly).Assembly.GetName().Name);
    }
}
