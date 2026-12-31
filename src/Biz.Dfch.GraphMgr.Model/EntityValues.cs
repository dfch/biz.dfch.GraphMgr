// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Buffers;
using System.Collections.Frozen;
using System.Collections.Immutable;
using System.Text;

namespace Biz.Dfch.GraphMgr.Model;

/// <summary>
/// Checks the text attributes and brings the category and the labels into canonical form.
/// </summary>
/// <remarks>
/// Owner decisions of 2026-12-28 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, questions 1.0040 and 1.0080): any character
/// that UTF-8 can encode; at most <see cref="MaxLength"/> characters for name, description, category, status and each label;
/// category, status and labels trimmed; labels in Unicode form C (NFC) and lowercase; a length is counted in Unicode code
/// points, as the <c>maxLength</c> keyword of JSON Schema counts; a name has no line break (question 1.0080).
/// </remarks>
public static class EntityValues
{
    /// <summary>
    /// The maximum length, in Unicode code points, of name, description, category, status and each label.
    /// </summary>
    public const int MaxLength = 4096;

    /// <summary>
    /// Gets the names that a property of a custom type must not have, compared without regard to case: the core
    /// attributes and the names kept for later core attributes (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question
    /// 7.0010). The core library refuses to start if a type uses one of them.
    /// </summary>
    /// <remarks>
    /// Confirmed by the owner on 2026-12-29; it can be extended until the first release and is frozen then, because a
    /// name added later would break every type that uses it (owner decision of 2026-12-30).
    /// </remarks>
    public static FrozenSet<string> ReservedNames { get; } = FrozenSet.Create(
        StringComparer.OrdinalIgnoreCase,
        "id", "type", "name", "description", "category", "status", "labels", "files", "src", "dst", "directed",
        "created", "updated", "etag", "version", "schemaVersion", "revision", "owner", "createdBy", "updatedBy",
        "deleted", "links", "tags");

    private static readonly SearchValues<char> _lineBreaks = SearchValues.Create("\r\n\u0085\u2028\u2029");

    /// <summary>Checks that a text attribute can be encoded as UTF-8 and is not too long.</summary>
    /// <param name="value">The value.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <exception cref="ArgumentException">
    /// The value contains a lone surrogate or is longer than <see cref="MaxLength"/> code points.
    /// </exception>
    internal static void CheckText(string value, string paramName)
    {
        if (!TryCountCodePoints(value, out var length))
        {
            throw new ArgumentException("The value contains a lone surrogate.", paramName);
        }

        if (length > MaxLength)
        {
            throw new ArgumentException(
                $"The value has {length} characters; at most {MaxLength} are allowed.", paramName);
        }
    }

    /// <summary>Checks that a value has no line break: CR, LF, NEL (U+0085), U+2028 or U+2029.</summary>
    /// <param name="value">The value.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <exception cref="ArgumentException">The value contains a line break.</exception>
    internal static void CheckSingleLine(string value, string paramName)
    {
        if (value.AsSpan().IndexOfAny(_lineBreaks) >= 0)
        {
            throw new ArgumentException("The value contains a line break.", paramName);
        }
    }

    /// <summary>Returns the category trimmed, after checking it.</summary>
    /// <param name="value">The category.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <returns>The trimmed value.</returns>
    /// <exception cref="ArgumentException">
    /// The value is <see langword="null"/>, empty or white space, contains a lone surrogate, or is longer than
    /// <see cref="MaxLength"/> code points after trimming.
    /// </exception>
    /// <remarks>
    /// Matching the value without regard to case against the built-in and configured categories is the job of the
    /// core library, which knows the configuration.
    /// </remarks>
    internal static string CanonicaliseCategory(string value, string paramName)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(value, paramName);
        var trimmed = value.Trim();
        CheckText(trimmed, paramName);
        return trimmed;
    }

    /// <summary>Returns the status trimmed, after checking it; the empty string means "no status".</summary>
    /// <param name="value">The status.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <returns>The trimmed status.</returns>
    /// <exception cref="ArgumentNullException">The value is <see langword="null"/>.</exception>
    /// <exception cref="ArgumentException">
    /// The value contains a lone surrogate, or is longer than <see cref="MaxLength"/> code points after trimming.
    /// </exception>
    /// <remarks>
    /// Matching the value without regard to case against the statuses that the entity's type declares is the job of
    /// the core library, which knows the type definitions (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0090).
    /// </remarks>
    internal static string CanonicaliseStatus(string value, string paramName)
    {
        ArgumentNullException.ThrowIfNull(value, paramName);
        var trimmed = value.Trim();
        CheckText(trimmed, paramName);
        return trimmed;
    }

    /// <summary>
    /// Returns the labels trimmed, in Unicode form C (NFC) and lowercase (invariant culture), without duplicates and in ordinal order (the
    /// order rule of the shard lines, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53), so that the stored form does not
    /// depend on the input.
    /// </summary>
    /// <param name="values">The labels; a default array counts as empty.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <returns>The canonical labels.</returns>
    /// <exception cref="ArgumentException">
    /// A value is <see langword="null"/>, empty or white space, contains a lone surrogate, or is longer than
    /// <see cref="MaxLength"/> code points after trimming.
    /// </exception>
    internal static ImmutableArray<string> CanonicaliseLabels(ImmutableArray<string> values, string paramName)
    {
        if (values.IsDefaultOrEmpty)
        {
            return [];
        }

        var isCanonical = true;
        var canonical = new string[values.Length];
        for (var i = 0; i < values.Length; i++)
        {
            var value = values[i];
            if (string.IsNullOrWhiteSpace(value))
            {
                throw new ArgumentException($"The value at index {i} is null, empty or white space.", paramName);
            }

            var label = value.Trim().Normalize(NormalizationForm.FormC).ToLowerInvariant();
            CheckText(label, paramName);
            canonical[i] = label;

            if (!string.Equals(label, value, StringComparison.Ordinal)
                || (i > 0 && string.CompareOrdinal(values[i - 1], value) >= 0))
            {
                isCanonical = false;
            }
        }

        if (isCanonical)
        {
            return values;
        }

        return [.. canonical.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)];
    }

    /// <summary>
    /// Returns the files without duplicates (ordinal comparison of the URI text), the first occurrence keeping its
    /// place, after checking that every URI is absolute (owner decision of 2026-12-30, QA
    /// 0f5ed941-4c05-498d-9330-e72c7e2f6194, question 1.0060).
    /// </summary>
    /// <param name="values">The URIs; a default array counts as empty.</param>
    /// <param name="paramName">The name of the property, for the exception.</param>
    /// <returns>The URIs, in the given order, without duplicates.</returns>
    /// <exception cref="ArgumentException">A URI is <see langword="null"/> or not absolute.</exception>
    internal static ImmutableArray<Uri> CanonicaliseFiles(ImmutableArray<Uri> values, string paramName)
    {
        if (values.IsDefaultOrEmpty)
        {
            return [];
        }

        var seen = new HashSet<string>(StringComparer.Ordinal);
        var hasDuplicates = false;
        for (var i = 0; i < values.Length; i++)
        {
            if (values[i] is not { IsAbsoluteUri: true } uri)
            {
                throw new ArgumentException($"The URI at index {i} is null or not absolute.", paramName);
            }

            hasDuplicates |= !seen.Add(uri.OriginalString);
        }

        if (!hasDuplicates)
        {
            return values;
        }

        seen.Clear();
        return [.. values.Where(uri => seen.Add(uri.OriginalString))];
    }

    /// <summary>Returns the time in UTC, cut to whole milliseconds, as GraphMgr stores it.</summary>
    /// <param name="value">The time.</param>
    /// <returns>The time in UTC (offset zero) without fractions of a millisecond.</returns>
    internal static DateTimeOffset ToStoredTime(DateTimeOffset value)
    {
        var ticks = value.UtcTicks;
        return new DateTimeOffset(ticks - (ticks % TimeSpan.TicksPerMillisecond), TimeSpan.Zero);
    }

    /// <summary>
    /// Counts the Unicode code points of a string, and checks that it can be encoded as UTF-8, that is, that it
    /// contains no lone UTF-16 surrogate.
    /// </summary>
    /// <param name="value">The string.</param>
    /// <param name="count">The number of code points, if the string can be encoded as UTF-8.</param>
    /// <returns><see langword="true"/> if every character can be encoded as UTF-8.</returns>
    internal static bool TryCountCodePoints(string value, out int count)
    {
        ArgumentNullException.ThrowIfNull(value);

        count = 0;
        var remaining = value.AsSpan();
        while (!remaining.IsEmpty)
        {
            if (Rune.DecodeFromUtf16(remaining, out _, out var consumed) != OperationStatus.Done)
            {
                return false;
            }

            remaining = remaining[consumed..];
            count++;
        }

        return true;
    }
}
