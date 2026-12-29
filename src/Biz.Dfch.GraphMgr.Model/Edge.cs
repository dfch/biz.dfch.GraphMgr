// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Text.Json.Serialization;

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// The built-in edge. Every custom edge type derives from it.
/// </summary>
/// <remarks>
/// <para>
/// The class is not abstract, so that GraphMgr can render any stored edge as a plain <see cref="Edge"/>, for example
/// when its type no longer resolves (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, question 7.0040).
/// </para>
/// <para>
/// The class does not check that <see cref="Src"/> and <see cref="Dst"/> resolve to nodes of allowed types: that
/// needs the graph and is the job of the core library (REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ
/// dbf313a2-9d40-4d7b-9938-2ebb4b43d816). How a C# edge type declares its allowed endpoint types (attributes, DEC
/// 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d) is not part of this draft.
/// </para>
/// </remarks>
public class Edge : Entity, IEdge
{
    /// <inheritdoc/>
    [JsonPropertyOrder(-32)]
    public required Guid Src { get; init; }

    /// <inheritdoc/>
    [JsonPropertyOrder(-31)]
    public required Guid Dst { get; init; }

    /// <inheritdoc/>
    [JsonPropertyOrder(-30)]
    public bool Directed { get; set; } = true;
}
