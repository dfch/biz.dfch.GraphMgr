// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Collections.Immutable;

namespace Biz.Dfch.GraphMgr.Model.V1;

/// <summary>
/// A node: a typed entity with the core attribute <see cref="Files"/> (REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9, which
/// still calls it <c>attachments</c>; renamed by the owner decision of 2026-12-28, QA
/// 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0080).
/// </summary>
public interface INode : IEntity
{
    /// <summary>
    /// Gets the files: zero or more absolute URIs without duplicates, in the given order, resolved by the storage
    /// provider of their scheme (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6); empty if the node has none.
    /// </summary>
    ImmutableArray<Uri> Files { get; }
}
