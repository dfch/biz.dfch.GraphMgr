// Seeded pseudo-random numbers (spike/perf/README.md section 4.4): xoshiro256** seeded through SplitMix64,
// one stream per purpose, keyed by an ASCII string: state = SplitMix64(seed XOR FNV-1a-64(key)).
// Never the clock, never Guid.NewGuid(). Only integer arithmetic, so the output is identical on every host.
namespace GraphMgr.Spike.Generator;

internal sealed class Rng
{
    public const ulong Seed = 20261213;

    private ulong s0, s1, s2, s3;

    private Rng(ulong splitMixState)
    {
        s0 = SplitMix64(ref splitMixState);
        s1 = SplitMix64(ref splitMixState);
        s2 = SplitMix64(ref splitMixState);
        s3 = SplitMix64(ref splitMixState);
    }

    /// <summary>The stream for one purpose, e.g. "s1m-r5/edges" or "s1m-r5-c3/samples".</summary>
    public static Rng Stream(string key) => new(Seed ^ Fnv1a64(key));

    /// <summary>A stream from a 64-bit sub-seed (used for the per-entity content stream).</summary>
    public static Rng FromSeed(ulong subSeed) => new(subSeed);

    public static ulong Fnv1a64(string key)
    {
        ulong hash = 0xcbf29ce484222325;
        foreach (char c in key)
        {
            if (c > 0x7f)
            {
                throw new ArgumentException("stream keys are ASCII", nameof(key));
            }
            hash ^= c;
            hash *= 0x100000001b3;
        }
        return hash;
    }

    private static ulong SplitMix64(ref ulong x)
    {
        ulong z = x += 0x9e3779b97f4a7c15;
        z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9;
        z = (z ^ (z >> 27)) * 0x94d049bb133111eb;
        return z ^ (z >> 31);
    }

    public ulong Next()
    {
        ulong result = ulong.RotateLeft(s1 * 5, 7) * 9;
        ulong t = s1 << 17;
        s2 ^= s0;
        s3 ^= s1;
        s1 ^= s2;
        s0 ^= s3;
        s2 ^= t;
        s3 = ulong.RotateLeft(s3, 45);
        return result;
    }

    /// <summary>Unbiased uniform integer in [0, n) (Lemire's multiply-and-reject method).</summary>
    public ulong NextBelow(ulong n)
    {
        if (n == 0)
        {
            throw new ArgumentOutOfRangeException(nameof(n));
        }
        ulong high = Math.BigMul(Next(), n, out ulong low);
        if (low < n)
        {
            ulong threshold = (0 - n) % n;
            while (low < threshold)
            {
                high = Math.BigMul(Next(), n, out low);
            }
        }
        return high;
    }

    public int NextInt(int n) => (int)NextBelow((ulong)n);

    /// <summary>Uniform integer in [lo, hi], both inclusive.</summary>
    public long NextRange(long lo, long hi) => lo + (long)NextBelow((ulong)(hi - lo + 1));

    /// <summary>True with the given probability in percent.</summary>
    public bool Percent(int percent) => NextBelow(100) < (ulong)percent;
}

/// <summary>Zipf law with exponent 1.0 over items 0..n-1 (item k has weight 1/(k+1)), integer weights floor(2^44/(k+1)).</summary>
internal sealed class Zipf
{
    private readonly ulong[] cumulative;

    public Zipf(int n)
    {
        cumulative = new ulong[n];
        ulong sum = 0;
        for (int k = 0; k < n; k++)
        {
            sum += (1UL << 44) / (ulong)(k + 1);
            cumulative[k] = sum;
        }
    }

    public int Count => cumulative.Length;

    public int Sample(Rng rng)
    {
        ulong r = rng.NextBelow(cumulative[^1]);
        int lo = 0, hi = cumulative.Length - 1;
        while (lo < hi)
        {
            int mid = (lo + hi) >>> 1;
            if (cumulative[mid] > r)
            {
                hi = mid;
            }
            else
            {
                lo = mid + 1;
            }
        }
        return lo;
    }
}
