// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Fixture.BadBuild;

/// <summary>Has a variable that is assigned but never used (CS0219).</summary>
public static class Warning
{
    /// <summary>Returns 1.</summary>
    /// <returns>Always 1.</returns>
    public static int Get()
    {
        int unused = 2;
        return 1;
    }
}
