// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Model.V1;

/// <summary>
/// An edge: a typed entity, stored separately from nodes, with the core attributes <see cref="Src"/> and
/// <see cref="Dst"/> (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56).
/// </summary>
/// <remarks>
/// <para>
/// Every edge is directed from <see cref="Src"/> to <see cref="Dst"/>, unless its type is undirected, that is,
/// implements <see cref="IUndirectedEdge"/>; there is no <c>directed</c> attribute (owner decisions of 2026-12-31, QA
/// 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0100).
/// </para>
/// <para>
/// Owner decisions of 2026-12-28 (question 1.0070): a self-loop (<see cref="Src"/> equal to <see cref="Dst"/>) is
/// allowed; parallel edges of the same type between the same nodes are allowed.
/// </para>
/// </remarks>
public interface IEdge : IEntity
{
    /// <summary>Gets the id of the source node; immutable.</summary>
    Guid Src { get; }

    /// <summary>Gets the id of the target node; immutable.</summary>
    Guid Dst { get; }
}
