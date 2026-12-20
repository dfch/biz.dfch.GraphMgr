#!/usr/bin/env bash
# Phase 140 gate (feat-1-spike-cs): build, env, check-sql, check-identity on two s10k datasets, the M5/M6 gate batch
# (s10k all ratios, s100k-r10, width 3), the negative test (visited check), all while holding bench.lock (retry every
# 20 s). Usage (from the worktree root):
#   bash /home/user/graphmgr-spike-data/tmp/feat1-gate-140/run.sh 2>&1 | tee /home/user/graphmgr-spike-data/tmp/feat1-gate-140/gate.log
set -euo pipefail
G=/home/user/graphmgr-spike-data/tmp/feat1-gate-140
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

echo "== 2 env, check-sql, check-identity"
$B env
SQLTMP=$(mktemp -d "$D/tmp/feat1-gate-140-sql.XXXXXX")
$B check-sql spike/perf/sql "$SQLTMP" "$D/s10k-r5-c3"
rm -rf "$SQLTMP"
$B check-identity "$D/s10k-r5-c3" "$D/s10k-r10-c2"

echo "== 3 gate batch (M5 st, M6 sqlite-mem and sqlite-file; s10k ratios 3, 5, 10 and s100k-r10; width 3)"
sha256sum "$D"/s10k-r*-c3/expected/visited.jsonl "$D"/s100k-r10-c3/expected/visited.jsonl > "$G/visited-before.sha256"
rm -rf "$G/results"
"$PY" spike/perf/scripts/launcher.py "$G/batches/gate.json" --results-dir "$G/results" | grep -v '^ok ' || true
R=$(ls "$G"/results/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$R"
echo "-- visited check log lines (count, text)"
grep -h 'visited check' "$G"/results/csharp/nxt/logs/*/*.log | sed 's/^ *//' | sort | uniq -c
echo "-- records by measurement, variant, size, status"
"$PY" - "$R" <<'PYEOF'
import collections, json, sys
c = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line)
    c[(r["measurement"], r["variant"], f"{r['size']}-r{r['ratio']}-c{r['shard_chars']}", r["status"])] += 1
for k, v in sorted(c.items()):
    print(*k, v)
PYEOF
echo "-- M5 and M6 metrics of s100k-r10-c3 run 1"
"$PY" - "$R" <<'PYEOF'
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    if r["size"] == "s100k" and r["run"] == 1:
        p = r["params"]
        print(r["measurement"], r["variant"], f"query={p['query']}", r["metric"], r["value"], r["unit"],
              f"sqlite_version={p['sqlite_version']}")
PYEOF

echo "== 4 negative test (temporary dataset root, visited count changed)"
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
    print(r["measurement"], r["variant"], r["run"], r["status"], r["metric"], (r["reason"] or "")[:160])
PYEOF
grep -h '^exit:' "$G"/results-neg/csharp/nxt/logs/*/*.log | sort | uniq -c
rm -rf "$G/negroot"
sha256sum -c --quiet "$G/visited-before.sha256" && echo "real expected/visited.jsonl files unchanged"
