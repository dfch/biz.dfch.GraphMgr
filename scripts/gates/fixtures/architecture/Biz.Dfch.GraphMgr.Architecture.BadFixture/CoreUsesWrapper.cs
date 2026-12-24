// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using Biz.Dfch.GraphMgr.Rest.Fixture;

namespace Biz.Dfch.GraphMgr.Core.Fixture;

/// <summary>
/// A core type that depends on a wrapper type: the violation of REQ-002 that
/// <c>LayerRules.CoreMustNotDependOnWrappers</c> must find (bad fixture, ACC-003).
/// </summary>
public static class CoreUsesWrapper
{
    /// <summary>Calls the wrapper.</summary>
    /// <returns>The result of the wrapper.</returns>
    public static int Run()
    {
        return WrapperController.Handle();
    }
}
