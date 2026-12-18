// POSIX calls that .NET has no exact API for (FEAT feat-1-spike-cs REQ-006, REQ-013, REQ-014; spike/perf/README.md
// sections 10, 9.6), through P/Invoke of glibc on x86_64 and aarch64 Linux (DllImport, no unsafe code; "libc" is
// mapped to libc.so.6 by the runtime; aarch64: FEAT feat-5-spike-dgx2 REQ-010):
// - stat(2) through the glibc symbol "stat" (exported since glibc 2.33; the hosts have 2.35, 2.39 and 2.43; before
//   2.33 only "__xstat" existed). It fills the glibc "struct stat" and gives st_size and the exact
//   st_mtime_ns = st_mtim.tv_sec * 1e9 + st_mtim.tv_nsec. The offsets used are the same on both architectures:
//   x86_64 (144 bytes) and the generic layout of aarch64 (128 bytes; verified on dgx2 with offsetof against the
//   system headers) have st_dev at 0, st_ino at 8, st_size at 48 and st_mtim at 88 (tv_nsec at 96); the 144-byte
//   buffer covers both. File.GetLastWriteTimeUtc has only 100 ns resolution
//   (DateTime ticks), so it is not used for the measured stat sweeps. glibc's stat is the same call Python's os.stat
//   makes (fstatat on the path).
// - fsync(2) of a directory (README 10 M3: "fsync the directory" after the rename): .NET cannot open a directory as a
//   file handle, so the directory is opened with open(O_RDONLY | O_DIRECTORY | O_CLOEXEC), fsync-ed and closed.
//   O_DIRECTORY differs per architecture: 0200000 on x86_64, 040000 on aarch64 (where 0200000 is O_DIRECT);
//   O_CLOEXEC is 02000000 on both.
// Paths are passed as NUL-terminated UTF-8 byte arrays (Utf8Z), encoded once by the caller; a blittable byte[] is
// pinned by the marshaller, not copied.
using System.Runtime.InteropServices;
using System.Text;

/// <summary><c>st_size</c> and the exact <c>st_mtime_ns</c> of one file.</summary>
internal readonly record struct FileStat(long Size, long MtimeNs);

internal static class Posix
{
    private const int ORdOnly = 0;
    private const int ODirectoryX64 = 0x10000; // 0200000 on x86_64
    private const int ODirectoryArm64 = 0x4000; // 040000 on aarch64
    private const int OCloexec = 0x80000; // 02000000 on x86_64 and aarch64

    /// <summary><c>O_DIRECTORY</c> of the running architecture (x86_64 or aarch64).</summary>
    private static int ODirectory =>
        RuntimeInformation.ProcessArchitecture == Architecture.Arm64 ? ODirectoryArm64 : ODirectoryX64;

    /// <summary>
    /// glibc <c>struct stat</c> of x86_64 (144 bytes) and aarch64 (128 bytes): <c>st_dev</c> at offset 0, <c>st_ino</c>
    /// at 8, <c>st_size</c> at 48, <c>st_mtim</c> at 88 on both.
    /// </summary>
    [StructLayout(LayoutKind.Explicit, Size = 144)]
    private struct StatBuffer
    {
        [FieldOffset(0)] public ulong Dev;
        [FieldOffset(8)] public ulong Ino;
        [FieldOffset(48)] public long Size;
        [FieldOffset(88)] public long MtimeSec;
        [FieldOffset(96)] public long MtimeNsec;
    }

    [DllImport("libc", EntryPoint = "stat", SetLastError = true)]
    private static extern int StatNative(byte[] path, out StatBuffer buffer);

    [DllImport("libc", EntryPoint = "open", SetLastError = true)]
    private static extern int OpenNative(byte[] path, int flags);

    [DllImport("libc", EntryPoint = "fsync", SetLastError = true)]
    private static extern int FsyncNative(int fd);

    [DllImport("libc", EntryPoint = "close", SetLastError = true)]
    private static extern int CloseNative(int fd);

    /// <summary>A path as NUL-terminated UTF-8, the argument form of the calls here.</summary>
    public static byte[] Utf8Z(string path)
    {
        byte[] result = new byte[Encoding.UTF8.GetByteCount(path) + 1];
        Encoding.UTF8.GetBytes(path, result);
        return result;
    }

    /// <summary>Checks that the struct layout and the open flags above apply (x86_64 or aarch64 Linux).</summary>
    /// <exception cref="CheckFailedException">Another OS or architecture.</exception>
    public static void CheckPlatform()
    {
        if (!OperatingSystem.IsLinux()
            || (RuntimeInformation.ProcessArchitecture != Architecture.X64
                && RuntimeInformation.ProcessArchitecture != Architecture.Arm64))
        {
            throw new CheckFailedException(
                "stat: the P/Invoke layout is for x86_64 and aarch64 Linux, not "
                + RuntimeInformation.RuntimeIdentifier);
        }
    }

    /// <summary>glibc <c>stat(path)</c>: <c>st_size</c> and the exact <c>st_mtime_ns</c>.</summary>
    /// <exception cref="IOException">The call failed (errno in the message).</exception>
    public static FileStat Stat(byte[] pathUtf8Z)
    {
        if (StatNative(pathUtf8Z, out StatBuffer b) != 0)
        {
            throw Error("stat", pathUtf8Z);
        }
        return new FileStat(b.Size, b.MtimeSec * 1_000_000_000 + b.MtimeNsec);
    }

    /// <summary>Whether two paths name the same file or directory (same <c>st_dev</c> and <c>st_ino</c>).</summary>
    /// <exception cref="CheckFailedException">Another OS or architecture.</exception>
    /// <exception cref="IOException">A <c>stat</c> failed.</exception>
    public static bool SameFile(string a, string b)
    {
        CheckPlatform();
        byte[] pa = Utf8Z(a);
        byte[] pb = Utf8Z(b);
        if (StatNative(pa, out StatBuffer sa) != 0)
        {
            throw Error("stat", pa);
        }
        if (StatNative(pb, out StatBuffer sb) != 0)
        {
            throw Error("stat", pb);
        }
        return sa.Dev == sb.Dev && sa.Ino == sb.Ino;
    }

    /// <summary>Opens a directory read-only, <c>fsync</c>s it and closes it.</summary>
    /// <exception cref="CheckFailedException">Another OS or architecture.</exception>
    /// <exception cref="IOException">A call failed (errno in the message).</exception>
    public static void FsyncDirectory(byte[] dirUtf8Z)
    {
        CheckPlatform();
        int fd = OpenNative(dirUtf8Z, ORdOnly | ODirectory | OCloexec);
        if (fd < 0)
        {
            throw Error("open", dirUtf8Z);
        }
        int rc = FsyncNative(fd);
        int errno = Marshal.GetLastPInvokeError();
        CloseNative(fd);
        if (rc != 0)
        {
            throw new IOException($"fsync {Decode(dirUtf8Z)}: errno {errno}");
        }
    }

    private static IOException Error(string call, byte[] pathUtf8Z) =>
        new($"{call} {Decode(pathUtf8Z)}: errno {Marshal.GetLastPInvokeError()}");

    private static string Decode(byte[] pathUtf8Z) => Encoding.UTF8.GetString(pathUtf8Z, 0, pathUtf8Z.Length - 1);
}
