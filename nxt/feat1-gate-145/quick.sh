#!/usr/bin/env bash
# Phase 145 quick functional test (not the gate): new measurements at s10k-r5-c3 under bench.lock.
set -euo pipefail
G=/home/user/graphmgr-spike-data/tmp/feat1-gate-145
source spike/perf/scripts/spike_env.sh
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
REAL=$GRAPHMGR_SPIKE_DATA
exec 8>"$REAL/bench.lock"
until flock -n 8; do echo "bench.lock busy, retry in 20 s"; sleep 20; done
export GRAPHMGR_SPIKE_DATA=$G/data
rm -rf "$G/results-quick" "$G/data/sqlite-cache"
"$PY" spike/perf/scripts/launcher.py "$G/batches/quick.json" --results-dir "$G/results-quick" --dataset-root "$REAL" 2>&1 | grep -v '^ok ' | grep -v -E '^\s*(Determining|All projects|Restored|spike-bench ->|Build succeeded|Time Elapsed|[0-9]+ (Warning|Error))' || true
R=$(ls "$G"/results-quick/csharp/nxt/*.jsonl)
"$PY" spike/perf/scripts/check_results.py "$R" | tail -2
