// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Fixture.BadFormat;

/// <summary>Builds without a warning, but the indentation is wrong.</summary>
public static class Unformatted
{
    /// <summary>Returns 1.</summary>
    /// <returns>Always 1.</returns>
    public static int Get()
    {
          return 1;
    }
}
