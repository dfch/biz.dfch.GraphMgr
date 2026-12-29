// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// An edge: a typed entity, stored separately from nodes, with the core attributes <see cref="Src"/>,
/// <see cref="Dst"/> and <see cref="Directed"/> (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56).
/// </summary>
/// <remarks>
/// Owner decisions of 2026-12-28 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0070): a self-loop
/// (<see cref="Src"/> equal to <see cref="Dst"/>) is allowed; parallel edges of the same type between the same nodes
/// are allowed; an undirected edge is followed from both ends whatever the direction filter of a traversal, its
/// endpoint constraints are checked as stored, and the undirected edges A–B and B–A are parallel edges.
/// </remarks>
public interface IEdge : IEntity
{
    /// <summary>Gets the id of the source node; immutable.</summary>
    Guid Src { get; }

    /// <summary>Gets the id of the target node; immutable.</summary>
    Guid Dst { get; }

    /// <summary>Gets a value indicating whether the edge is directed; <see langword="true"/> by default.</summary>
    bool Directed { get; }
}
