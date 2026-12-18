// Ready signal of the launcher contract (spike/perf/README.md section 9.3). One Stopwatch.GetTimestamp() read
// (CLOCK_MONOTONIC in ns on Linux) gives both the line "ready <t_ready_ns>\n" written to GRAPHMGR_SPIKE_READY_FD and
// the metric t1 = (t_ready_ns - GRAPHMGR_SPIKE_T0_NS) / 1e6 ms; the launcher fails a job whose t1 record differs from
// the ready line by more than 0.002 ms.
using System.Diagnostics;
using System.Globalization;
using System.Text;
using Microsoft.Win32.SafeHandles;

/// <summary>The instant of the ready signal: the clock read and T1 derived from it.</summary>
/// <param name="TReadyNs">The <c>Stopwatch.GetTimestamp()</c> value written to the pipe.</param>
/// <param name="T1Ms">T0 to ready in ms, rounded to three decimals, from the same clock read.</param>
internal readonly record struct ReadyPoint(long TReadyNs, double T1Ms);

/// <summary>Writes the ready signal exactly once per process.</summary>
internal sealed class ReadySignal
{
    private const string FdVariable = "GRAPHMGR_SPIKE_READY_FD";
    private const string T0Variable = "GRAPHMGR_SPIKE_T0_NS";

    private readonly int fd;
    private readonly long t0Ns;
    private ReadyPoint? point;

    private ReadySignal(int fd, long t0Ns)
    {
        this.fd = fd;
        this.t0Ns = t0Ns;
    }

    /// <summary>The ready point, or <c>null</c> before <see cref="Signal"/>.</summary>
    public ReadyPoint? Point => point;

    /// <summary>Reads the launcher's environment (README 9.3 step 3).</summary>
    /// <exception cref="JobFileException">A variable is missing or not an integer.</exception>
    public static ReadySignal FromEnvironment() => new((int)Variable(FdVariable), Variable(T0Variable));

    /// <summary>Signals ready: one clock read, the ready line on the descriptor, and T1 from the same read.</summary>
    /// <exception cref="InvalidOperationException">Ready was already signalled.</exception>
    public ReadyPoint Signal()
    {
        if (point is not null)
        {
            throw new InvalidOperationException("ready signal written twice");
        }
        long now = Stopwatch.GetTimestamp();
        // Integer rounding to whole microseconds, so the double is exactly the three-decimal value.
        long micros = (now - t0Ns + 500) / 1000;
        point = new ReadyPoint(now, micros / 1000.0);
        byte[] line = Encoding.ASCII.GetBytes($"ready {now.ToString(CultureInfo.InvariantCulture)}\n");
        using (var pipe = new FileStream(new SafeFileHandle(fd, ownsHandle: true), FileAccess.Write, bufferSize: 0))
        {
            pipe.Write(line);
        }
        return point.Value;
    }

    private static long Variable(string name)
    {
        string? text = Environment.GetEnvironmentVariable(name);
        return long.TryParse(text, NumberStyles.None, CultureInfo.InvariantCulture, out long value)
            ? value
            : throw new JobFileException($"environment variable {name} is missing or not an integer: '{text}'");
    }
}
