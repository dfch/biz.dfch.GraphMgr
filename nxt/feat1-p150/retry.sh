#!/bin/bash
# retry.sh HOST: wait until the host's lock is free (checked every 2 min; no waiting submission is left), then run the
# resumable driver; repeat after a busy lock.
H=$1; OUT=~/graphmgr-spike-data/tmp/feat1-p150
case $H in jsys1) L=/work/graphmgr-spike-data/bench.lock;; *) L='~/graphmgr-spike-data/bench.lock';; esac
free() { if [ $H = nxt ]; then ( flock -n 9 ) 9>$HOME/graphmgr-spike-data/bench.lock; else ssh -o BatchMode=yes $H "( flock -n 9 ) 9>$L"; fi; }
while true; do
  until free; do sleep 30; done
  $OUT/probe-driver.sh $H >> $OUT/driver-$H.out 2>&1
  rc=$?; [ $rc -ne 75 ] && { echo "$H driver exit $rc"; exit $rc; }
  # remove our own busy run directories (status "done 75") left on the host
  CLEAN='for r in "$D"/tmp/remote-run-*-cs-*; do [ "$(cat "$r/status" 2>/dev/null)" = "done 75" ] && rm -rf "$r"; done; true'
  if [ $H = nxt ]; then D=$HOME/graphmgr-spike-data bash -c "$CLEAN"; else ssh -o BatchMode=yes $H "D=\$(dirname $L); $CLEAN"; fi
  sleep 30
done
