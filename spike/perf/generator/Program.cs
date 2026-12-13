// Deterministic data generator of the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-002 to REQ-004, REQ-014).
// Contract: spike/perf/README.md sections 4 to 7. Usage:
//   spike-generator generate --data <dir> --size <s10k|s100k|s1m|s12m> --ratio <3|5|10> --chars <2|3>
//   spike-generator generate --data <dir> --all
// The seed is fixed (20261213). An existing dataset is not overwritten. Progress, timings and the peak working set
// go to stderr.
using System.Diagnostics;
using GraphMgr.Spike.Generator;

string[] sizes = ["s10k", "s100k", "s1m", "s12m"];
int[] ratios = [3, 5, 10];
int[] widths = [2, 3];

string? data = null, size = null;
int ratio = 0, chars = 0;
bool all = false;
try
{
    if (args.Length == 0 || args[0] != "generate")
    {
        return Usage();
    }
    for (int i = 1; i < args.Length; i++)
    {
        switch (args[i])
        {
            case "--data":
                data = args[++i];
                break;
            case "--size":
                size = args[++i];
                break;
            case "--ratio":
                ratio = int.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture);
                break;
            case "--chars":
                chars = int.Parse(args[++i], System.Globalization.CultureInfo.InvariantCulture);
                break;
            case "--all":
                all = true;
                break;
            default:
                return Usage();
        }
    }
}
catch (Exception e) when (e is IndexOutOfRangeException or FormatException)
{
    return Usage();
}
if (data == null || all == (size != null) || (!all && (!sizes.Contains(size) || !ratios.Contains(ratio) || !widths.Contains(chars))))
{
    return Usage();
}

Directory.CreateDirectory(data);
foreach (string s in all ? sizes : [size!])
{
    foreach (int r in all ? ratios : [ratio])
    {
        int[] todo = (all ? widths : [chars])
            .Where(c => !Directory.Exists(Path.Combine(data, DatasetWriter.DatasetName(s, r, c))))
            .ToArray();
        foreach (int c in (all ? widths : [chars]).Except(todo))
        {
            Console.Error.WriteLine($"{DatasetWriter.DatasetName(s, r, c)}: exists, not overwritten");
        }
        if (todo.Length == 0)
        {
            continue;
        }
        var sw = Stopwatch.StartNew();
        var model = Model.Build(s, r);
        double modelS = sw.Elapsed.TotalSeconds;
        var derived = Derived.Compute(model);
        Console.Error.WriteLine(
            $"{model.Name}: model {modelS:F1} s, lists and BFS {sw.Elapsed.TotalSeconds - modelS:F1} s");
        foreach (int c in todo)
        {
            var w = Stopwatch.StartNew();
            DatasetWriter.Write(data, model, derived, c);
            Console.Error.WriteLine(
                $"{DatasetWriter.DatasetName(s, r, c)}: written in {w.Elapsed.TotalSeconds:F1} s, " +
                $"peak working set {Process.GetCurrentProcess().PeakWorkingSet64 / (1024 * 1024)} MiB");
        }
    }
}
return 0;

static int Usage()
{
    Console.Error.WriteLine("usage: spike-generator generate --data <dir> --size <s10k|s100k|s1m|s12m> --ratio <3|5|10> --chars <2|3>");
    Console.Error.WriteLine("       spike-generator generate --data <dir> --all");
    return 2;
}
