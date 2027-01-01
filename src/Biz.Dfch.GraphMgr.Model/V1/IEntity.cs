// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Collections.Immutable;

namespace Biz.Dfch.GraphMgr.Model.V1;

/// <summary>
/// The core attributes that every node and every edge has (REQ 2026f706-e8cd-42c7-be67-db7746c16374, Typed Entity),
/// plus the category, the labels and the status of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (questions 1.0020,
/// 1.0030 and 1.0090).
/// </summary>
/// <remarks>
/// The in-memory contract is both (owner decision of 2026-12-31, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517, question
/// 7.0080): the interfaces are the read contract, getters only, through which the core library hands entities to
/// readers; the base classes <see cref="Node"/> and <see cref="Edge"/> are the definition contract, from which type
/// authors derive. Reads do not take the write lock, so the writer uses copy-on-write: it never changes an object that
/// readers can see, but builds a changed copy and replaces the reference. Entities are immutable after construction:
/// every property of the built-in types has an init accessor (owner decision of 2027-01-01, DEC
/// ad34e8d1-ba76-4176-affc-31f843d94961).
/// </remarks>
public interface IEntity
{
    /// <summary>Gets the id: allocated by GraphMgr, immutable; a caller-supplied id is ignored (REQ 0bdb2cfa).</summary>
    /// <remarks><see cref="Guid.Empty"/> means that GraphMgr has not allocated an id yet.</remarks>
    Guid Id { get; }

    /// <summary>Gets the type string; immutable (a type change is a delete plus a create).</summary>
    /// <remarks>
    /// The full .NET name of the type, also for the built-in and the unversioned types, for example
    /// <c>Biz.Dfch.GraphMgr.Model.V1.Node</c> or <c>Company.Product.Types.V1.MyNode</c>; a versioned type
    /// carries its major version <c>V&lt;major&gt;</c> as the last segment of its namespace, also when it is
    /// nested: the class <c>Inner</c> nested in <c>Outer</c> has the type string
    /// <c>Some.Namespace.V1.Outer+Inner</c> (owner decisions of 2026-12-29 to 2026-12-31, QA 6395a109, questions
    /// 7.0010 and 7.0020; DEC 5402a723-e5b3-470e-898a-cd19d35ca777). The built-in types are versioned; a user type
    /// should be.
    /// </remarks>
    string Type { get; }

    /// <summary>
    /// Gets the name: required, not blank, one line, not unique (owner decision K1; owner decision of 2026-12-28, QA
    /// 0f5ed941, question 1.0080).
    /// </summary>
    string Name { get; }

    /// <summary>
    /// Gets the description: required, the empty string by default; plain text, line breaks are allowed (owner
    /// decisions of 2026-12-28 and 2026-12-30, QA 0f5ed941, question 1.0080, which changes owner decision K1 of REQ
    /// 2026f706).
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
    /// Owner decisions of 2026-12-29 and 2026-12-30 (QA 0f5ed941, question 1.0090): exactly one status; default
    /// <c>""</c>; any status can follow any status; GraphMgr attaches no behaviour to a status. A type may declare its
    /// statuses; the core library then accepts only those and <c>""</c>, matched without regard to case and stored in
    /// the declared spelling. A type that declares none accepts any text, as the built-in <see cref="Node"/> and
    /// <see cref="Edge"/>.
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
    /// Stored as ISO 8601 with three millisecond digits and <c>Z</c>, for example <c>2026-12-28T22:44:01.123Z</c> or
    /// <c>2026-12-28T22:44:01.000Z</c> (owner decisions of 2026-12-28 and 2026-12-30, QA 0f5ed941, question 1.0010).
    /// </remarks>
    DateTimeOffset Created { get; }

    /// <summary>Gets the time of the last update, in UTC and whole milliseconds; set by GraphMgr.</summary>
    /// <remarks>Two writes within the same millisecond leave it unchanged; <see cref="ETag"/> tells them apart.</remarks>
    DateTimeOffset Updated { get; }

    /// <summary>
    /// Gets the entity tag: XXH3, 64 bits, as 16 hexadecimal characters, over the UTF-8 bytes of the stored line
    /// without its line ending; computed by the core library, never stored (owner decisions of 2026-12-28 to
    /// 2026-12-30, QA 0f5ed941, question 1.0010).
    /// </summary>
    /// <remarks>
    /// A write may carry an ETag; if it does not match the stored entity, the write is rejected. A write without an
    /// ETag is allowed (the last write wins). A write that changes nothing changes neither the line nor the ETag. A
    /// CRLF line ending is read as LF, so the ETag does not depend on it. Empty until the core library sets it.
    /// </remarks>
    string ETag { get; }
}
