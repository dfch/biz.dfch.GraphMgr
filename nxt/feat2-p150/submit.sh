#!/bin/bash
# submit.sh <host-run> <batch-file> <name>: submit once the host lock is free; resubmit on exit 75 (R2, no queueing).
HR=$1; BATCH=$2; NAME=$3
OUT=~/graphmgr-spike-data/tmp/feat2-p150/$NAME.out
cd /home/user/src/biz.dfch.GraphMgr.tree/feat-2-spike-py || exit 1
source spike/perf/scripts/spike_env.sh >/dev/null
case $HR in nxt|nxt-w8) H=nxt;; *) H=$HR;; esac
lockfree() {
  if [ $H = nxt ]; then flock -n ~/graphmgr-spike-data/bench.lock true
  else ssh -o BatchMode=yes $H 'D=~/graphmgr-spike-data; [ -d /work/graphmgr-spike-data ] && D=/work/graphmgr-spike-data; flock -n $D/bench.lock true'; fi
}
for attempt in $(seq 1 100); do
  until lockfree; do sleep 60; done
  echo "attempt $attempt $(date -u +%FT%TZ)" >> $OUT.attempts
  "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/remote_run.py run --host-run $HR --batch $BATCH --snapshot --lock-wait 0 --preflight auto --poll 30 > $OUT 2>&1
  rc=$?
  echo "exit $rc" >> $OUT
  [ $rc -ne 75 ] && exit $rc
  sleep 600
done
