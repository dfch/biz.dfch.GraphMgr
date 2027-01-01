// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Collections.Immutable;
using System.Text.Json.Serialization;

namespace Biz.Dfch.GraphMgr.Model.V1;

/// <summary>
/// The base class of <see cref="Node"/> and <see cref="Edge"/>: it holds the core attributes of
/// <see cref="IEntity"/>.
/// </summary>
/// <remarks>
/// <para>
/// DRAFT (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 7.0030). Custom types derive from <see cref="Node"/> or
/// <see cref="Edge"/>, never from this class directly. Their type-specific attributes are ordinary properties,
/// written flat next to the core attributes (owner decision of 2026-12-29, question 7.0010); a property must not
/// have one of the <see cref="EntityValues.ReservedNames"/>. The order of the core attributes in a line is pinned with
/// <see cref="JsonPropertyOrderAttribute"/> (question 7.0020); the type-specific attributes follow in declaration
/// order. Keys are camelCase; the core library sets the naming policy.
/// </para>
/// <para>
/// The class does not enforce the rules of the write path. GraphMgr allocates <see cref="Id"/>, sets
/// <see cref="Created"/>, <see cref="Updated"/> and <see cref="ETag"/>, and ignores the values that a caller supplies
/// for them (REQ 2026f706-e8cd-42c7-be67-db7746c16374, REQ
/// 0bdb2cfa-6c79-41e7-988e-c973a2124cc8). The class keeps only the invariants that hold for every instance: a
/// non-blank type, name and category, the rules of the text attributes, labels in canonical form, and timestamps in
/// UTC and whole milliseconds.
/// </para>
/// </remarks>
public abstract class Entity : IEntity
{
    private readonly string _type = string.Empty;
    private string _name = string.Empty;
    private string _description = string.Empty;
    private string _category = Categories.None;
    private string _status = string.Empty;
    private ImmutableArray<string> _labels = [];
    private DateTimeOffset _created;
    private DateTimeOffset _updated;

    /// <inheritdoc/>
    [JsonPropertyOrder(-100)]
    public Guid Id { get; init; }

    /// <inheritdoc/>
    /// <exception cref="ArgumentException">The value is <see langword="null"/>, empty or white space.</exception>
    [JsonPropertyOrder(-90)]
    public required string Type
    {
        get => _type;
        init
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(value);
            _type = value;
        }
    }

    /// <inheritdoc/>
    /// <exception cref="ArgumentException">
    /// The value is <see langword="null"/>, empty or white space, contains a line break, is longer than
    /// <see cref="EntityValues.MaxLength"/> characters, or contains a lone surrogate.
    /// </exception>
    [JsonPropertyOrder(-80)]
    public required string Name
    {
        get => _name;
        init
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(value);
            EntityValues.CheckText(value, nameof(Name));
            EntityValues.CheckSingleLine(value, nameof(Name));
            _name = value;
        }
    }

    /// <inheritdoc/>
    /// <exception cref="ArgumentNullException">The value is <see langword="null"/>.</exception>
    /// <exception cref="ArgumentException">
    /// The value is longer than <see cref="EntityValues.MaxLength"/> characters, or contains a lone surrogate.
    /// </exception>
    [JsonPropertyOrder(-70)]
    public string Description
    {
        get => _description;
        init
        {
            ArgumentNullException.ThrowIfNull(value);
            EntityValues.CheckText(value, nameof(Description));
            _description = value;
        }
    }

    /// <inheritdoc/>
    /// <remarks>The init accessor trims white space.</remarks>
    /// <exception cref="ArgumentException">
    /// The value is <see langword="null"/>, empty or white space, longer than <see cref="EntityValues.MaxLength"/>
    /// characters after trimming, or contains a lone surrogate.
    /// </exception>
    [JsonPropertyOrder(-60)]
    public string Category
    {
        get => _category;
        init => _category = EntityValues.CanonicaliseCategory(value, nameof(Category));
    }

    /// <inheritdoc/>
    /// <remarks>The init accessor trims white space; the empty string means "no status".</remarks>
    /// <exception cref="ArgumentNullException">The value is <see langword="null"/>.</exception>
    /// <exception cref="ArgumentException">
    /// The value is longer than <see cref="EntityValues.MaxLength"/> characters after trimming, or contains a lone
    /// surrogate.
    /// </exception>
    [JsonPropertyOrder(-50)]
    public string Status
    {
        get => _status;
        init => _status = EntityValues.CanonicaliseStatus(value, nameof(Status));
    }

    /// <inheritdoc/>
    /// <remarks>
    /// The init accessor trims the values, normalises them to Unicode form C (NFC) and lowercases them, then removes
    /// duplicates and sorts them in ordinal order.
    /// </remarks>
    /// <exception cref="ArgumentException">
    /// A value is <see langword="null"/>, empty or white space, longer than <see cref="EntityValues.MaxLength"/>
    /// characters after trimming, or contains a lone surrogate.
    /// </exception>
    [JsonPropertyOrder(-40)]
    public ImmutableArray<string> Labels
    {
        get => _labels;
        init => _labels = EntityValues.CanonicaliseLabels(value, nameof(Labels));
    }

    /// <inheritdoc/>
    /// <remarks>The init accessor converts the value to UTC and cuts it to whole milliseconds.</remarks>
    [JsonPropertyOrder(-20)]
    public DateTimeOffset Created
    {
        get => _created;
        init => _created = EntityValues.ToStoredTime(value);
    }

    /// <inheritdoc/>
    /// <remarks>The init accessor converts the value to UTC and cuts it to whole milliseconds.</remarks>
    [JsonPropertyOrder(-10)]
    public DateTimeOffset Updated
    {
        get => _updated;
        init => _updated = EntityValues.ToStoredTime(value);
    }

    /// <inheritdoc/>
    /// <remarks>Never written to the line (question 1.0010).</remarks>
    [JsonIgnore]
    [JsonPropertyName("etag")]
    public string ETag { get; init; } = string.Empty;
}
