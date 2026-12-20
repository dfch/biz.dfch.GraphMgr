#!/bin/bash
# chain.sh <host> : check-identity (under lock), then the probe batches one after another (R2).
H=$1; T=~/graphmgr-spike-data/tmp/feat2-p150
cd /home/user/src/biz.dfch.GraphMgr.tree/feat-2-spike-py || exit 1
source spike/perf/scripts/spike_env.sh >/dev/null
if [ "$H" != nxt ]; then
  for attempt in $(seq 1 100); do
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/remote_run.py exec --host $H --snapshot --lock-wait 0 -- 'for py in "$GRAPHMGR_SPIKE_VENV/bin/python" "$GRAPHMGR_SPIKE_VENV_FT/bin/python"; do "$py" spike/perf/python/bench.py check-identity "$GRAPHMGR_SPIKE_DATA"/s10k-r*-c? "$GRAPHMGR_SPIKE_DATA"/s100k-r*-c? 2>&1 | grep -E "^check-identity|DIFFER"; echo "exit ${PIPESTATUS[0]}"; done' > $T/identity-$H.out 2>&1
    grep -q 'lock busy' $T/identity-$H.out || break; sleep 60
  done
fi
for fam in m1 m1b write query sqlite; do
  $T/submit.sh $H spike/perf/python/batches/py-probe-$fam.json probe-$fam-$H || echo "probe-$fam-$H exit $?" >> $T/chain-$H.log
  echo "probe-$fam-$H done $(date -u +%T)" >> $T/chain-$H.log
done
echo "chain $H finished" >> $T/chain-$H.log
