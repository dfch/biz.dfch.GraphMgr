#!/bin/bash
# Usage: probe-driver.sh HOSTRUN  -- version check, then all probe batches one after another (R2), --snapshot, --lock-wait 0.
set -u
HR=$1; H=$HR
OUT=~/graphmgr-spike-data/tmp/feat1-p150
cd /home/user/src/biz.dfch.GraphMgr.tree/feat-1-spike-cs
source spike/perf/scripts/spike_env.sh >/dev/null
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
V=$OUT/version2-$H.out
if ! grep -q '^exit 0' $V 2>/dev/null; then
  "$PY" spike/perf/scripts/remote_run.py exec --host $H --snapshot --lock-wait 0 -- \
    'uv run --no-project --python "$GRAPHMGR_SPIKE_PY" spike/perf/scripts/env_capture.py --no-write; dotnet spike/perf/dotnet/bin/Release/net10.0/spike-bench.dll env' > $V 2>&1
  rc=$?; echo "exit $rc" >> $V
  if grep -q 'lock busy' $V; then echo "$H: lock busy (version check), stopping driver"; exit 75; fi
fi
for b in m1 m1b-st-jsonschema-net m1b-st-njsonschema m1b-par-jsonschema-net m1b-par-njsonschema m1b-par-sgc-jsonschema-net m1b-par-sgc-njsonschema write query sqlite; do
  f=$OUT/probe-$H-$b.out
  grep -q '^exit 0' $f 2>/dev/null && continue
  "$PY" spike/perf/scripts/remote_run.py run --host-run $HR --batch spike/perf/dotnet/batches/cs-probe-$b.json \
     --snapshot --lock-wait 0 --preflight auto --poll 30 > $f 2>&1
  rc=$?; echo "exit $rc" >> $f
  echo "$(date -Iseconds) $H cs-probe-$b exit $rc"
  if [ $rc -eq 75 ]; then echo "$H: lock busy, stopping driver"; exit 75; fi
done
echo "$H: all probes done"
