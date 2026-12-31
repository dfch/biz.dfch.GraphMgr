// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// Marks an edge type as undirected. The interface has no members: an edge type implements it to declare that its
/// edges have no direction, for example a UML connector.
/// </summary>
/// <remarks>
/// <para>
/// Owner decisions of 2026-12-31 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0100): undirectedness is a
/// property of the edge type, not an attribute of the edge. A C# edge type implements this interface, and its
/// subtypes inherit it; a JSON edge type declares a flag in its envelope, and the class generated for it implements
/// this interface. An edge whose type does not resolve is treated as directed.
/// </para>
/// <para>
/// For the edges of an undirected type (question 1.0070): <see cref="IEdge.Src"/> and <see cref="IEdge.Dst"/> are
/// stored, but their order has no meaning; the edge is followed from both ends and counted as incoming and outgoing;
/// its endpoint constraints are checked as stored; the edges A–B and B–A are parallel edges.
/// </para>
/// </remarks>
/// <example>
/// <code>
/// namespace Company.Product.Types.V1_0_0;
///
/// public class Connector : Edge, IUndirectedEdge
/// {
/// }
/// </code>
/// </example>
public interface IUndirectedEdge : IEdge
{
}
