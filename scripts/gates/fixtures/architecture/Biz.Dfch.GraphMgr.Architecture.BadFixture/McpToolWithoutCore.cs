// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Mcp.Fixture;

/// <summary>
/// A wrapper type that does not depend on the core library: the violation of REQ-002 that
/// <c>LayerRules.WrappersMustDependOnCore</c> must find (bad fixture, ACC-003).
/// </summary>
public static class McpToolWithoutCore
{
    /// <summary>A member that does its own work instead of calling the core library.</summary>
    /// <returns>Always 2.</returns>
    public static int Handle()
    {
        return 2;
    }
}
