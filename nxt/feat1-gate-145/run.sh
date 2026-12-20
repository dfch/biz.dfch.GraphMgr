#!/usr/bin/env bash
# Phase 145 gate (feat-1-spike-cs): build, env, check-sql, check-identity on two s10k datasets, the s10k smoke batch
# cs-smoke-s10k (every C# measurement, prep-cache-backed M6c/M6c-o), check_results, the batch check (mode 1, plus a
# deliberately removed configuration in a temporary copy), the completeness check (mode 2), and the negative tests,
# all while holding bench.lock (retry every 20 s). GRAPHMGR_SPIKE_DATA points at $G/data for the launcher, so the
# prepared caches and work directories land in the gate directory; datasets come from the real root via
# --dataset-root. Usage (from the worktree root):
#   bash /home/user/graphmgr-spike-data/tmp/feat1-gate-145/run.sh 2>&1 | tee /home/user/graphmgr-spike-data/tmp/feat1-gate-145/gate.log
set -euo pipefail
G=/home/user/graphmgr-spike-data/tmp/feat1-gate-145
source spike/perf/scripts/spike_env.sh
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
B=spike/perf/dotnet/bin/Release/net10.0/spike-bench
D=$GRAPHMGR_SPIKE_DATA
exec 8>"$D/bench.lock"
until flock -n 8; do echo "bench.lock busy, retry in 20 s"; sleep 20; done
echo "bench.lock held from $(date -Is)"

echo "== 1 build"
sha256sum spike/perf/dotnet/packages.lock.json
(cd spike/perf/dotnet && dotnet restore --locked-mode && dotnet build -c Release --no-restore -nologo --no-incremental) \
  | grep -E 'Warning\(s\)|Error\(s\)|error|warning' || true
sha256sum spike/perf/dotnet/packages.lock.json

echo "== 2 env, check-sql, check-identity"
$B env
SQLTMP=$(mktemp -d "$D/tmp/feat1-gate-145-sql.XXXXXX")
$B check-sql spike/perf/sql "$SQLTMP" "$D/s10k-r5-c3"
rm -rf "$SQLTMP"
$B check-identity "$D/s10k-r5-c3" "$D/s10k-r10-c2"

echo "== 3 smoke batch cs-smoke-s10k ($(date -Is))"
cp spike/perf/dotnet/batches/cs-smoke-s10k.json "$G/batches/"
find "$D"/s10k-r*-c* -type f \( -path '*/nodes/*' -o -path '*/edges/*' -o -path '*/writes/*' \) -print0 \
  | sort -z | xargs -0 sha256sum > "$G/s10k-before.sha256"
rm -rf "$G/results" "$G/data"; mkdir -p "$G/data/tmp"
SECONDS=0
GRAPHMGR_SPIKE_DATA="$G/data" "$PY" spike/perf/scripts/launcher.py "$G/batches/cs-smoke-s10k.json" \
  --results-dir "$G/results" --dataset-root "$D" > "$G/smoke-launcher.log" 2>&1
echo "smoke batch wall time: $SECONDS s ($(date -Is))"
grep -E '^batch ' "$G/smoke-launcher.log"
grep -E '^(failed|stopped|skipped) ' "$G/smoke-launcher.log" || echo "no failed, stopped or skipped job (warm-ups included)"
R=$(ls "$G"/results/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$R" | tail -2
sha256sum -c --quiet "$G/s10k-before.sha256" && echo "s10k shard and write-list files unchanged ($(wc -l < "$G/s10k-before.sha256") files)"
echo "-- prepared caches (launcher prep-cache accepted: exit 0, cache.db exists, no non-empty cache.db-wal)"
find "$G/data/sqlite-cache" -type f -printf '%P %s bytes\n' | sort
grep -c 'prep-cache failed' "$R" || true
echo "-- records by measurement, variant, status"
"$PY" - "$R" <<'PYEOF'
import collections, json, sys
c = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line)
    c[(r["measurement"], r["variant"], r["lib"], r["status"])] += 1
for k, v in sorted(c.items()):
    print(*k, v)
PYEOF
echo "-- check lines of the job logs (count, text with ids masked)"
grep -h -E 'M6c(-o)? check after ready|M4c watcher|M4c write check|M4b:|M6w write check' "$G"/results/csharp/nxt/logs/*/*.log \
  | sed -E 's/^ *//; s/first [0-9]+ shards written, [0-9]+ writes/first N shards written, W writes/; s/(matched events|ignored events|on .tmp files|on shard files|Renamed) [0-9]+/\1 n/g' \
  | sort | uniq -c
echo "-- M4c watcher lines (raw, distinct)"
grep -h 'M4c watcher' "$G"/results/csharp/nxt/logs/*/*.log | sed 's/^ *//' | sort | uniq -c | sort -rn | head -5
grep -h 'Error event' "$G"/results/csharp/nxt/logs/*/*.log | head -3 || true
echo "-- one set of metrics (s10k-r5-c3 run 1) of M4b, M4c, M6d, M6w, M6c, M6c-o"
"$PY" - "$R" <<'PYEOF'
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    p = r["params"]
    if r["ratio"] == 5 and r["shard_chars"] == 3 and r["run"] == 1 and r["measurement"] in ("M4b", "M4c", "M6d", "M6w", "M6c", "M6c-o"):
        if r["measurement"] in ("M6c", "M6c-o") and p["changes"] != 10:
            continue
        if r["metric"].endswith(("_p95", "_count")):
            continue
        print(r["measurement"], r["variant"], f"cache={p['cache']}", f"changes={p['changes']}", f"kind={p['kind']}",
              r["metric"], r["value"], r["unit"], f"sqlite={p['sqlite_version']}")
PYEOF

echo "== 4 batch check (mode 1) and completeness (mode 2)"
"$PY" spike/perf/dotnet/batches/check_matrix.py batches
python3 spike/perf/dotnet/batches/make_batches.py --check
rm -rf "$G/batches-removed"; cp -r spike/perf/dotnet/batches "$G/batches-removed"
python3 - "$G/batches-removed/cs-sqlite.json" <<'PYEOF'
import json, sys
p = sys.argv[1]
b = json.load(open(p))
gone = b["configurations"].pop(7)
print("removed from the copy:", json.dumps(gone))
json.dump(b, open(p, "w"))
PYEOF
"$PY" spike/perf/dotnet/batches/check_matrix.py batches "$G/batches-removed" || echo "mode 1 exit code $? (expected 1)"
echo "-- mode 2 over the smoke results, unfiltered (expected gaps: every non-smoke cell)"
"$PY" spike/perf/dotnet/batches/check_matrix.py results "$R" | tail -1 || true
"$PY" spike/perf/dotnet/batches/check_matrix.py results "$R" | grep -c '^missing' || true
echo "-- mode 2 restricted to the smoke cells (host run nxt, size s10k)"
"$PY" spike/perf/dotnet/batches/check_matrix.py results "$R" --host-runs nxt --sizes s10k && echo "mode 2 (s10k, nxt): exit 0"

echo "== 5 negative tests (temporary dataset root)"
python3 "$G/make_negroot.py" "$D" "$G/negroot"
rm -rf "$G/results-neg" "$G/data-neg"; mkdir -p "$G/data-neg/tmp"
GRAPHMGR_SPIKE_DATA="$G/data-neg" "$PY" spike/perf/scripts/launcher.py "$G/batches/neg.json" \
  --results-dir "$G/results-neg" --dataset-root "$G/negroot" 2>&1 | grep -E '^(ok|failed|stopped|skipped) ' | sort | uniq -c || true
RN=$(ls "$G"/results-neg/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$RN" | tail -1
"$PY" - "$RN" <<'PYEOF'
import collections, json, sys
c = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line)
    c[(r["measurement"], f"c{r['shard_chars']}", r["status"], r["metric"], (r["reason"] or "")[:150])] += 1
for k, v in sorted(c.items()):
    print(v, *k)
PYEOF
grep -h '^exit:' "$G"/results-neg/csharp/nxt/logs/*/*.log | sort | uniq -c
rm -rf "$G/negroot" "$G/data-neg"
sha256sum -c --quiet "$G/s10k-before.sha256" && echo "real s10k shard and write-list files unchanged"
echo "gate done $(date -Is)"
