#!/bin/bash
# usage: drive.sh <host-run> <label>...   sequential, one submission at a time
cd /home/user/src/biz.dfch.GraphMgr.tree/feat-1-spike-cs || exit 1
source spike/perf/scripts/spike_env.sh >/dev/null
L=/home/user/graphmgr-spike-data/tmp/feat1-p150-nxt-logs
HR=$1; shift
for label in "$@"; do
  while true; do
    echo "$(date -u +%FT%TZ) submit $HR $label" >> $L/drive-$HR.log
    date -u +%FT%TZ > $L/$HR-$label.start
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/remote_run.py run --host-run $HR --batch spike/perf/dotnet/batches/$label.json --commit d84fe46 --lock-wait 0 --preflight auto > $L/$HR-$label.log 2>&1
    rc=$?
    date -u +%FT%TZ > $L/$HR-$label.end
    echo "$(date -u +%FT%TZ) $HR $label exit $rc" >> $L/drive-$HR.log
    if [ $rc -eq 75 ]; then sleep 600; continue; fi
    break
  done
  if [ $rc -ne 0 ]; then echo "STOP: $label exit $rc" >> $L/drive-$HR.log; exit 1; fi
  f=$(grep -o "spike/perf/results/csharp/$HR/[0-9TZ]*-$label.jsonl" $L/$HR-$label.log | tail -1)
  if [ -z "$f" ] || grep -qv '"status":"ok"' "$f"; then echo "STOP: $label non-ok records or no file ($f)" >> $L/drive-$HR.log; exit 2; fi
  echo "$(date -u +%FT%TZ) $HR $label fetched $f" >> $L/drive-$HR.log
done
echo "ALL DONE" >> $L/drive-$HR.log
