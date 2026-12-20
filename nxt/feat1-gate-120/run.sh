#!/usr/bin/env bash
# Phase 120 gate (feat-1-spike-cs): gate batch and negative fixture test, under bench.lock.
# Usage (from the worktree root): bash /home/user/graphmgr-spike-data/tmp/feat1-gate-120/run.sh
set -euo pipefail
G=/home/user/graphmgr-spike-data/tmp/feat1-gate-120
source spike/perf/scripts/spike_env.sh
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
"$PY" spike/perf/scripts/launcher.py "$G/batches/gate.json" --results-dir "$G/results"
"$PY" spike/perf/scripts/launcher.py "$G/batches/neg.json" --results-dir "$G/results-neg" --dataset-root "$G/negroot"
