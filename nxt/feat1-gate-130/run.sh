#!/usr/bin/env bash
# Phase 130 gate (feat-1-spike-cs): build, env, check-sql, check-identity over all s10k and s100k datasets, the M3/M4
# gate batch, dataset checksums before/after, the negative test (old check, byte identity, write check), all while
# holding bench.lock (retry every 20 s).
# Usage (from the worktree root): bash /home/user/graphmgr-spike-data/tmp/feat1-gate-130/run.sh 2>&1 | tee .../gate.log
set -euo pipefail
G=/home/user/graphmgr-spike-data/tmp/feat1-gate-130
source spike/perf/scripts/spike_env.sh
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
B=spike/perf/dotnet/bin/Release/net10.0/spike-bench
D=$GRAPHMGR_SPIKE_DATA
exec 8>"$D/bench.lock"
until flock -n 8; do echo "bench.lock busy, retry in 20 s"; sleep 20; done

echo "== 1 build"
sha256sum spike/perf/dotnet/packages.lock.json
(cd spike/perf/dotnet && dotnet restore --locked-mode && dotnet build -c Release --no-restore -nologo --no-incremental) \
  | grep -E 'Warning\(s\)|Error\(s\)|error|warning' || true
sha256sum spike/perf/dotnet/packages.lock.json

echo "== 2 env, check-sql"
$B env
SQLTMP=$(mktemp -d "$D/tmp/feat1-gate-130-sql.XXXXXX")
$B check-sql spike/perf/sql "$SQLTMP" "$D/s10k-r5-c3"
rm -rf "$SQLTMP"

echo "== 3 check-identity (all s10k and s100k datasets)"
$B check-identity "$D"/s10k-r*-c* "$D"/s100k-r*-c*

sums() { (cd "$D" && find s10k-r*-c* s1m-r5-c3 -path '*/nodes/*' -o -path '*/edges/*' -o -path '*/writes/*' -type f \
  | sort | xargs sha256sum); }
echo "== 4 gate batch (M3, M4 (s), M4 (h) cold+warm at s10k all ratios and widths; s1m-r5-c3)"
sums > "$G/datasets-before.sha256"
rm -rf "$G/results"
"$PY" spike/perf/scripts/launcher.py "$G/batches/gate.json" --results-dir "$G/results" | grep -v '^ok ' || true
sums > "$G/datasets-after.sha256"
R=$(ls "$G"/results/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$R"
cmp "$G/datasets-before.sha256" "$G/datasets-after.sha256" && echo "datasets unchanged: $(wc -l < "$G/datasets-after.sha256") files (sha256 before = after)"
echo "dataset shard files with more than one link: $(cd "$D" && find s10k-r*-c* s1m-r5-c3 -name '*.jsonl' -links +1 | wc -l)"
echo "-- check log lines (count, text)"
grep -h 'M3 byte identity\|M3 write check\|M4 (' "$G"/results/csharp/nxt/logs/*/*.log | sed 's/^ *//' \
  | sed -E 's/median shard .*/median shard .../' | sort | uniq -c
echo "-- metrics of s1m-r5-c3 run 1"
"$PY" - "$R" <<'PYEOF'
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r["size"] == "s1m" and r["run"] == 1:
        p = r["params"]
        print(r["measurement"], r["variant"], f"cache={p['cache']} fsync={p['fsync']} kind={p['kind']}",
              r["metric"], r["value"], r["unit"], f"threads={p['threads']}")
PYEOF

echo "== 5 negative test (temporary dataset root)"
python3 "$G/make_negroot.py" "$D" "$G/negroot"
rm -rf "$G/results-neg"
"$PY" spike/perf/scripts/launcher.py "$G/batches/neg.json" --results-dir "$G/results-neg" --dataset-root "$G/negroot" \
  | grep -v '^ ' || true
RN=$(ls "$G"/results-neg/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$RN"
"$PY" - "$RN" <<'PYEOF'
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    print(r["shard_chars"], r["run"], r["status"], r["metric"], (r["reason"] or "")[:150])
PYEOF
grep -h '^exit:' "$G"/results-neg/csharp/nxt/logs/*/*.log | sort | uniq -c
rm -rf "$G/negroot"
