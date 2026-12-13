// Canonical JSON encoding (spike/perf/README.md section 5): compact, keys in insertion order, only '"' and '\'
// escaped, plain decimal integers, no floats. A value is a JObj (ordered object), JArr, string, long, bool or null.
using System.Text;

namespace GraphMgr.Spike.Generator;

/// <summary>An ordered JSON object; the key order is the insertion order.</summary>
internal sealed class JObj : List<KeyValuePair<string, object?>>
{
    public JObj Add(string key, object? value)
    {
        Add(new KeyValuePair<string, object?>(key, value));
        return this;
    }

    public int IndexOf(string key) => FindIndex(p => p.Key == key);

    public object? this[string key]
    {
        get => this[IndexOf(key)].Value;
        set => this[IndexOf(key)] = new KeyValuePair<string, object?>(key, value);
    }

    public void Remove(string key) => RemoveAt(IndexOf(key));

    public void InsertAfter(string after, string key, object? value) =>
        Insert(IndexOf(after) + 1, new KeyValuePair<string, object?>(key, value));

    public JObj Clone()
    {
        var copy = new JObj();
        foreach (var (key, value) in this)
        {
            copy.Add(key, value switch
            {
                JObj o => o.Clone(),
                JArr a => new JArr(a),
                _ => value,
            });
        }
        return copy;
    }
}

internal sealed class JArr : List<object?>
{
    public JArr() { }

    public JArr(IEnumerable<object?> items) : base(items) { }
}

/// <summary>A growable ASCII byte buffer.</summary>
internal sealed class ByteBuf
{
    private byte[] data = new byte[4096];

    public int Length { get; private set; }

    public ReadOnlySpan<byte> Span => data.AsSpan(0, Length);

    public void Clear() => Length = 0;

    public void Append(byte b)
    {
        if (Length == data.Length)
        {
            Array.Resize(ref data, data.Length * 2);
        }
        data[Length++] = b;
    }

    public void Append(string ascii)
    {
        foreach (char c in ascii)
        {
            Append((byte)c);
        }
    }

    public byte[] ToArray() => Span.ToArray();
}

internal static class Json
{
    /// <summary>Serializes one value canonically and appends a '\n' if requested.</summary>
    public static void Write(ByteBuf buf, object? value)
    {
        switch (value)
        {
            case null:
                buf.Append("null");
                break;
            case string s:
                WriteString(buf, s);
                break;
            case bool b:
                buf.Append(b ? "true" : "false");
                break;
            case int i:
                WriteInt(buf, i);
                break;
            case long l:
                WriteInt(buf, l);
                break;
            case JObj o:
                buf.Append((byte)'{');
                for (int k = 0; k < o.Count; k++)
                {
                    if (k > 0)
                    {
                        buf.Append((byte)',');
                    }
                    WriteString(buf, o[k].Key);
                    buf.Append((byte)':');
                    Write(buf, o[k].Value);
                }
                buf.Append((byte)'}');
                break;
            case JArr a:
                buf.Append((byte)'[');
                for (int k = 0; k < a.Count; k++)
                {
                    if (k > 0)
                    {
                        buf.Append((byte)',');
                    }
                    Write(buf, a[k]);
                }
                buf.Append((byte)']');
                break;
            default:
                throw new InvalidOperationException($"unsupported JSON value type {value.GetType()}");
        }
    }

    public static byte[] Line(object? value)
    {
        var buf = new ByteBuf();
        Write(buf, value);
        buf.Append((byte)'\n');
        return buf.ToArray();
    }

    private static void WriteString(ByteBuf buf, string s)
    {
        buf.Append((byte)'"');
        foreach (char c in s)
        {
            if (c < 0x20 || c > 0x7e)
            {
                throw new InvalidOperationException($"non-printable or non-ASCII character U+{(int)c:x4} in generated data");
            }
            if (c == '"' || c == '\\')
            {
                buf.Append((byte)'\\');
            }
            buf.Append((byte)c);
        }
        buf.Append((byte)'"');
    }

    private static void WriteInt(ByteBuf buf, long v)
    {
        if (v < 0)
        {
            throw new InvalidOperationException("generated integers are non-negative");
        }
        buf.Append(v.ToString(System.Globalization.CultureInfo.InvariantCulture));
    }
}

internal static class Fmt
{
    private const string Hex = "0123456789abcdef";

    /// <summary>Lowercase UUID text xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx of a 128-bit value (most significant nibble first).</summary>
    public static string Uuid(UInt128 v) => string.Create(36, v, static (span, value) =>
    {
        int p = 0;
        for (int i = 0; i < 32; i++)
        {
            if (i is 8 or 12 or 16 or 20)
            {
                span[p++] = '-';
            }
            span[p++] = Hex[(int)(value >> (124 - 4 * i)) & 0xf];
        }
    });

    /// <summary>The first <paramref name="chars"/> hex characters of an id: its shard prefix.</summary>
    public static string Prefix(UInt128 v, int chars)
    {
        var sb = new StringBuilder(chars);
        for (int i = 0; i < chars; i++)
        {
            sb.Append(Hex[(int)(v >> (124 - 4 * i)) & 0xf]);
        }
        return sb.ToString();
    }

    public static string HexDigits(Rng rng, int count)
    {
        var sb = new StringBuilder(count);
        while (sb.Length < count)
        {
            ulong x = rng.Next();
            for (int i = 0; i < 16 && sb.Length < count; i++)
            {
                sb.Append(Hex[(int)(x >> (60 - 4 * i)) & 0xf]);
            }
        }
        return sb.ToString();
    }

    /// <summary>UTC timestamp yyyy-MM-ddTHH:mm:ss.fffZ of milliseconds since the Unix epoch.</summary>
    public static string Timestamp(long unixMs)
    {
        var t = DateTime.UnixEpoch.AddMilliseconds(unixMs);
        return string.Create(24, t, static (s, t) =>
        {
            Digits(s[..4], t.Year);
            s[4] = '-';
            Digits(s.Slice(5, 2), t.Month);
            s[7] = '-';
            Digits(s.Slice(8, 2), t.Day);
            s[10] = 'T';
            Digits(s.Slice(11, 2), t.Hour);
            s[13] = ':';
            Digits(s.Slice(14, 2), t.Minute);
            s[16] = ':';
            Digits(s.Slice(17, 2), t.Second);
            s[19] = '.';
            Digits(s.Slice(20, 3), t.Millisecond);
            s[23] = 'Z';
        });
    }

    private static void Digits(Span<char> span, int value)
    {
        for (int i = span.Length - 1; i >= 0; i--)
        {
            span[i] = (char)('0' + value % 10);
            value /= 10;
        }
    }
}
