import json, sys, re
from pathlib import Path
R = Path("/home/user/src/biz.dfch.GraphMgr.tree/feat-1-spike-cs/spike/perf/results/env")
for h in sys.argv[1:]:
    t = Path(f"/home/user/graphmgr-spike-data/tmp/feat1-p150/version2-{h}.out").read_text()
    now = json.loads(next(l for l in t.splitlines() if l.startswith('{"runtime_version"')))
    ref = json.loads((R / f"{h}.json").read_text())
    diffs = [k for k in set(now) | set(ref["dotnet_bench_env"]) if now.get(k) != ref["dotnet_bench_env"].get(k)]
    oks = [l.split()[1].rstrip(":") for l in t.splitlines() if l.startswith("ok ")]
    bad = [l for l in t.splitlines() if re.match(r"(FAIL|OVERRIDE) ", l)]
    print(f"{h}: env_capture --no-write: {re.search(r'version check on \S+: (\w+)', t).group(1)}; {len(oks)} items ok ({', '.join(oks)}); FAIL/OVERRIDE: {bad or 'none'}; "
          f"spike-bench env vs results/env/{h}.json dotnet_bench_env: {'identical' if not diffs else 'differs in ' + str(diffs)} "
          f"(runtime {now['runtime_version']}, sqlite {now['sqlite_version']}, JsonSchema.Net {now['assemblies']['JsonSchema.Net'].split('+')[0]}, NJsonSchema {now['assemblies']['NJsonSchema'].split('+')[0]}, processor_count {now['processor_count']})")
