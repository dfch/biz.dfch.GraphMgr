// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Collections.Immutable;

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// The core attributes that every node and every edge has (REQ 2026f706-e8cd-42c7-be67-db7746c16374, Typed Entity),
/// plus the category, the labels and the status of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (questions 1.0020,
/// 1.0030 and 1.0090).
/// </summary>
/// <remarks>
/// DRAFT. The in-memory contract (an interface, base classes, or both) is open: QA
/// 6395a109-4b6d-40b9-aa65-7bc7c5d25517, question 7.0080. This draft uses both: an interface for generic read access
/// and base classes that implement it.
/// </remarks>
public interface IEntity
{
    /// <summary>Gets the id: allocated by GraphMgr, immutable; a caller-supplied id is ignored (REQ 0bdb2cfa).</summary>
    /// <remarks><see cref="Guid.Empty"/> means that GraphMgr has not allocated an id yet.</remarks>
    Guid Id { get; }

    /// <summary>Gets the type string; immutable (a type change is a delete plus a create).</summary>
    /// <remarks>DRAFT. The form of the type string is open: QA 6395a109, question 7.0010.</remarks>
    string Type { get; }

    /// <summary>
    /// Gets the name: required, not blank, one line, not unique (owner decision K1; owner decision of 2026-12-28, QA
    /// 0f5ed941, question 1.0080).
    /// </summary>
    string Name { get; }

    /// <summary>
    /// Gets the description: required, the empty string by default; line breaks are allowed (owner decision of
    /// 2026-12-28, QA 0f5ed941, question 1.0080, which changes owner decision K1 of REQ 2026f706).
    /// </summary>
    string Description { get; }

    /// <summary>Gets the category; <see cref="Categories.None"/> by default.</summary>
    /// <remarks>
    /// Exactly one category, a plain string (owner decisions of 2026-12-28, QA 0f5ed941, question 1.0020). Only a
    /// built-in category (<see cref="Categories"/>) or one of the JSON configuration can be assigned; the core library
    /// checks this. A category read from a shard line that is neither is kept and displayed as it is, and the entity
    /// stays writable.
    /// </remarks>
    string Category { get; }

    /// <summary>Gets the status; the empty string ("no status") by default.</summary>
    /// <remarks>
    /// Owner decisions of 2026-12-29 (QA 0f5ed941, question 1.0090): exactly one status; default <c>""</c>; any status
    /// can follow any status; GraphMgr attaches no behaviour to a status. DRAFT, recommended and not decided: a type
    /// may declare its statuses (the core library then accepts only those and <c>""</c>, matched without regard to
    /// case); a type that declares none accepts any text, as the built-in <see cref="Node"/> and <see cref="Edge"/>.
    /// </remarks>
    string Status { get; }

    /// <summary>
    /// Gets the labels: free text defined by the user, zero or more, in canonical form, in ordinal order and without
    /// duplicates.
    /// </summary>
    /// <remarks>
    /// Owner decisions of 2026-12-28 (QA 0f5ed941, question 1.0040): trimmed, NFC, lowercase; any character that
    /// UTF-8 can encode; at most <see cref="EntityValues.MaxLength"/> characters each. Held as an immutable sorted
    /// array; the core library interns the strings when it loads the lines (question 2.0010).
    /// </remarks>
    ImmutableArray<string> Labels { get; }

    /// <summary>Gets the creation time, in UTC and whole milliseconds; set by GraphMgr, immutable.</summary>
    /// <remarks>
    /// Stored as ISO 8601 with milliseconds and <c>Z</c>, for example <c>2026-12-28T22:44:01.123Z</c> (owner decision
    /// of 2026-12-28, QA 0f5ed941, question 1.0010).
    /// </remarks>
    DateTimeOffset Created { get; }

    /// <summary>Gets the time of the last update, in UTC and whole milliseconds; set by GraphMgr.</summary>
    /// <remarks>Two writes within the same millisecond leave it unchanged; <see cref="ETag"/> tells them apart.</remarks>
    DateTimeOffset Updated { get; }

    /// <summary>
    /// Gets the entity tag: it changes with every change of the stored line; a write that carries an ETag is rejected
    /// if the stored entity has another one (owner decision of 2026-12-28, QA 0f5ed941, question 1.0010).
    /// </summary>
    /// <remarks>
    /// A hash of the stored line, computed by the core library and never stored, so that it also changes when the
    /// line is edited outside the API: XXH3, 64 bits, as 16 hexadecimal characters (owner decisions of 2026-12-28).
    /// Empty until the core library sets it.
    /// </remarks>
    string ETag { get; }
}
