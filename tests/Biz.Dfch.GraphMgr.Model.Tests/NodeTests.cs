// SPDX-License-Identifier: AGPL-3.0-only
// SPDX-FileCopyrightText: 2026 Ronald Rink, d-fens GmbH, https://d-fens.ch

using System.Globalization;
using Biz.Dfch.GraphMgr.Model.V1;

namespace Biz.Dfch.GraphMgr.Model.Tests;

public sealed class NodeTests
{
    [Fact]
    public void NewNodeHasEmptyListsAndNoId()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1" };

        Assert.Equal(Guid.Empty, node.Id);
        Assert.Equal(Categories.None, node.Category);
        Assert.False(node.Labels.IsDefault);
        Assert.Empty(node.Labels);
        Assert.False(node.Files.IsDefault);
        Assert.Empty(node.Files);
        Assert.Equal(string.Empty, node.Description);
    }

    [Theory]
    [InlineData("")]
    [InlineData(" ")]
    public void BlankNameThrows(string name)
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = name });
    }

    [Fact]
    public void BlankTypeThrows()
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = " ", Name = "n1" });
    }

    [Fact]
    public void LabelsAreLowercaseSortedOrdinalAndWithoutDuplicates()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = ["b", "a", "B", "iOS", "a"] };

        Assert.Equal(["a", "b", "ios"], node.Labels);
    }

    [Fact]
    public void LabelsAcceptAnyUtf8Character()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = ["Größe 🚀", "tab\there", "a/b \"c\""] };

        Assert.Equal(["a/b \"c\"", "größe 🚀", "tab\there"], node.Labels);
    }

    [Fact]
    public void LoneSurrogateInLabelThrows()
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = ["ok", "bad\ud800"] });
    }

    [Fact]
    public void LoneSurrogateInCategoryThrows()
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Category = "bad\udc00" });
    }

    [Fact]
    public void BuiltInCategoriesAreNoneAndSystem()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Category = Categories.System };

        Assert.Equal("system", node.Category);
        Assert.Equal("none", Categories.None);
    }

    [Fact]
    public void LabelsAndCategoryAreTrimmed()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = [" urgent", "urgent ", "\tUrgent\n"], Category = " infra " };

        Assert.Equal(["urgent"], node.Labels);
        Assert.Equal("infra", node.Category);
    }

    [Fact]
    public void TextOfMaxLengthIsAccepted()
    {
        var text = new string('x', EntityValues.MaxLength);

        var node = new Node { Type = typeof(Node).FullName!, Name = text, Description = text, Category = text, Labels = [text] };

        Assert.Equal(text, node.Name);
        Assert.Equal(text, node.Description);
        Assert.Equal(text, node.Category);
        Assert.Equal([text], node.Labels);
    }

    [Fact]
    public void LengthIsCountedInCodePoints()
    {
        // 4 096 emoji are 8 192 UTF-16 code units, but 4 096 code points.
        var text = string.Concat(Enumerable.Repeat("🚀", EntityValues.MaxLength));

        var node = new Node { Type = typeof(Node).FullName!, Name = text };

        Assert.Equal(text, node.Name);
    }

    [Fact]
    public void TextLongerThanMaxLengthThrows()
    {
        var text = new string('x', EntityValues.MaxLength + 1);
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = text });
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Description = text });
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Category = text });
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = [text] });
    }

    [Fact]
    public void LengthIsCheckedAfterTrimming()
    {
        var text = " " + new string('x', EntityValues.MaxLength) + " ";

        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Category = text, Labels = [text] };

        Assert.Equal(EntityValues.MaxLength, node.Category.Length);
        Assert.Equal(EntityValues.MaxLength, node.Labels[0].Length);
    }

    [Fact]
    public void LabelsAreNormalisedToNfc()
    {
        // "e" plus a combining acute accent becomes the single code point U+00E9.
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = ["cafe\u0301", "caf\u00e9"] };

        Assert.Equal(["caf\u00e9"], node.Labels);
    }

    [Theory]
    [InlineData("a\nb")]
    [InlineData("a\rb")]
    [InlineData("a\u0085b")]
    [InlineData("a\u2028b")]
    [InlineData("a\u2029b")]
    public void NameWithLineBreakThrows(string name)
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = name });
    }

    [Fact]
    public void DescriptionAllowsLineBreaksAndEmpty()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Description = "line 1\nline 2" };

        Assert.Equal("line 1\nline 2", node.Description);

        var empty = new Node { Type = typeof(Node).FullName!, Name = "n1", Description = string.Empty };

        Assert.Equal(string.Empty, empty.Description);
    }

    [Fact]
    public void NullDescriptionThrows()
    {
        Assert.Throws<ArgumentNullException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Description = null! });
    }

    [Fact]
    public void TimestampsAreUtcInWholeMilliseconds()
    {
        var local = new DateTimeOffset(2026, 12, 28, 22, 44, 1, 123, TimeSpan.FromHours(1));

        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Created = local.AddTicks(9_999), Updated = local };

        var expected = new DateTimeOffset(2026, 12, 28, 21, 44, 1, 123, TimeSpan.Zero);
        Assert.Equal(expected, node.Created);
        Assert.Equal(TimeSpan.Zero, node.Created.Offset);
        Assert.Equal(expected, node.Updated);
        Assert.Equal(
            "2026-12-28T21:44:01.123Z",
            node.Created.UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture));
    }

    [Fact]
    public void ETagIsEmptyUntilSet()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1" };

        Assert.Equal(string.Empty, node.ETag);
    }

    [Fact]
    public void StatusIsEmptyByDefaultAndTrimmed()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1" };

        Assert.Equal(string.Empty, node.Status);

        var inReview = new Node { Type = typeof(Node).FullName!, Name = "n1", Status = " In Review " };

        Assert.Equal("In Review", inReview.Status);

        var blank = new Node { Type = typeof(Node).FullName!, Name = "n1", Status = "   " };

        Assert.Equal(string.Empty, blank.Status);
    }

    [Fact]
    public void InvalidStatusThrows()
    {
        Assert.Throws<ArgumentNullException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Status = null! });
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Status = new string('x', EntityValues.MaxLength + 1) });
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Status = "bad\ud800" });
    }

    [Fact]
    public void CanonicalLabelsAreKeptAsGiven()
    {
        string[] labels = ["a", "b"];
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = [.. labels] };

        Assert.Equal(labels, node.Labels);
    }

    [Fact]
    public void BlankCategoryThrows()
    {
        Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Category = " " });
        Assert.Throws<ArgumentNullException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Category = null! });
    }

    [Fact]
    public void DefaultArrayCountsAsEmpty()
    {
        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = default };

        Assert.False(node.Labels.IsDefault);
        Assert.Empty(node.Labels);
    }

    [Theory]
    [InlineData("")]
    [InlineData("  ")]
    public void BlankLabelThrows(string label)
    {
        var ex = Assert.Throws<ArgumentException>(() => new Node { Type = typeof(Node).FullName!, Name = "n1", Labels = ["ok", label] });
        Assert.Equal("Labels", ex.ParamName);
    }

    [Fact]
    public void AbsoluteFilesKeepTheirOrder()
    {
        var b = new Uri("https://example.com/b");
        var a = new Uri("file:///tmp/a");

        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Files = [b, a] };

        Assert.Equal([b, a], node.Files);
    }

    [Fact]
    public void DuplicateFilesAreRemovedKeepingTheFirstOccurrence()
    {
        var a = new Uri("https://example.com/a");
        var b = new Uri("https://example.com/b");

        var node = new Node { Type = typeof(Node).FullName!, Name = "n1", Files = [b, a, new Uri("https://example.com/b")] };

        Assert.Equal([b, a], node.Files);
    }

    [Fact]
    public void RelativeFileThrows()
    {
        var ex = Assert.Throws<ArgumentException>(
            () => new Node { Type = typeof(Node).FullName!, Name = "n1", Files = [new Uri("docs/a.pdf", UriKind.Relative)] });
        Assert.Equal("Files", ex.ParamName);
    }

    [Fact]
    public void CustomTypeDerivesFromNode()
    {
        var node = new Machine { Type = "Company.Product.Types.V1.Machine", Name = "m1", Hostname = "host1" };

        Assert.IsAssignableFrom<Node>(node);
        Assert.Equal("Company.Product.Types.V1.Machine", node.Type);
    }

    private sealed class Machine : Node
    {
        public string? Hostname { get; init; }
    }
}
