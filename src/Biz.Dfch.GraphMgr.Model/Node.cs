// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Collections.Immutable;
using System.Text.Json.Serialization;

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// The built-in node. Every custom node type derives from it.
/// </summary>
/// <remarks>
/// The class is not abstract, so that GraphMgr can render any stored node as a plain <see cref="Node"/>, for example
/// when its type no longer resolves (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, question 7.0040).
/// </remarks>
/// <example>
/// A custom type in its user's own namespace; its type string is its full .NET name,
/// <c>Company.Product.Types.V1_0_0.Machine</c> (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, questions 7.0010 and
/// 7.0020):
/// <code>
/// namespace Company.Product.Types.V1_0_0;
///
/// public class Machine : Node
/// {
///     public string? Hostname { get; set; }
/// }
/// </code>
/// </example>
public class Node : Entity, INode
{
    private ImmutableArray<Uri> _files = [];

    /// <inheritdoc/>
    /// <exception cref="ArgumentException">A URI is <see langword="null"/> or not absolute.</exception>
    [JsonPropertyOrder(-30)]
    public ImmutableArray<Uri> Files
    {
        get => _files;
        set => _files = EntityValues.CanonicaliseFiles(value, nameof(Files));
    }
}

