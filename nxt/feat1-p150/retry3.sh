#!/bin/bash
# retry3.sh HOST: never touches bench.lock. Reads the status files of the remote-run directories (read only); when no
# run is starting, waiting or running and no own driver is active, starts the resumable driver, which submits through
# remote_run.py --lock-wait 0 only. Repeats after a busy lock.
H=$1; OUT=~/graphmgr-spike-data/tmp/feat1-p150
case $H in jsys1) DD=/work/graphmgr-spike-data;; *) DD='$HOME/graphmgr-spike-data';; esac
Q="for s in $DD/tmp/remote-run-*/status; do [ -f \"\$s\" ] && cat \"\$s\"; done | grep -qE '^(starting|waiting-lock|running)' && exit 1; exit 0"
idle() { if [ $H = nxt ]; then bash -c "$Q"; else ssh -o BatchMode=yes $H "$Q"; fi; }
while true; do
  until ! pgrep -f "probe-driver.sh $H\$" >/dev/null && idle; do sleep 60; done
  $OUT/probe-driver.sh $H >> $OUT/driver-$H.out 2>&1
  rc=$?; [ $rc -ne 75 ] && { echo "$H driver exit $rc"; exit $rc; }
  sleep 300
done
