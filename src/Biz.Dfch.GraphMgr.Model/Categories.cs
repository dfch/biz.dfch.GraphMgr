// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// The built-in categories. They are built with the program, so code that uses them is checked at compile time.
/// </summary>
/// <remarks>
/// <para>
/// A category is a plain string (owner decisions of 2026-12-28, QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question
/// 1.0020). One list serves nodes and edges; no type restricts it. The core library loads the further categories
/// from the JSON configuration at start; GraphMgr refuses to
/// start if a key is defined twice, also if two keys differ only in case. Only a built-in or configured category can
/// be assigned; the input is matched without regard to case and stored in the category's spelling. A category read
/// from a shard line that is neither built in nor configured is kept and displayed as it is.
/// </para>
/// </remarks>
public static class Categories
{
    /// <summary>The default category of every node and edge (owner decision of 2026-12-28).</summary>
    public const string None = "none";

    /// <summary>
    /// The built-in category <c>system</c> (owner decision of 2026-12-28); assignable like any other category, without
    /// a special meaning (owner decision of 2026-12-30).
    /// </summary>
    public const string System = "system";
}

