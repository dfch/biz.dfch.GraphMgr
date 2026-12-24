// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Rest.Fixture;

/// <summary>Stands for a type of the REST API wrapper (bad fixture, ACC-003).</summary>
public static class WrapperController
{
    /// <summary>A member that the core type of the fixture calls.</summary>
    /// <returns>Always 1.</returns>
    public static int Handle()
    {
        return 1;
    }
}
