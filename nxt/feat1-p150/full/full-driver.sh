#!/bin/bash
# full-driver.sh HOST LABEL...  -- feat-1 Task 150.116/150.120: full C# batches on one jsys host, strictly one after
# another (R2). Each batch: remote_run.py run --commit d84fe46 --lock-wait 0 --preflight auto. A busy lock (exit 75):
# delete our own "done 75" run dir by exact name, wait 10 min, resubmit (never several waiting submissions).
# Any other non-zero exit stops the driver. Resumable: a label whose .out ends with "exit 0" is skipped.
set -u
H=$1; shift
OUT=/home/user/graphmgr-spike-data/tmp/feat1-p150/full
REPO=/home/user/src/biz.dfch.GraphMgr.tree/feat-1-spike-cs
COMMIT=d84fe46
cd "$REPO" || exit 1
source spike/perf/scripts/spike_env.sh >/dev/null
PY="$GRAPHMGR_SPIKE_VENV/bin/python"
case $H in jsys1) RD=/work/graphmgr-spike-data;; jsys0) RD=/home/user/graphmgr-spike-data;; *) echo "bad host"; exit 2;; esac
LOG=$OUT/log-$H.txt
for L in "$@"; do
  f=$OUT/full-$H-$L.out
  if tail -1 "$f" 2>/dev/null | grep -q '^exit 0$'; then echo "$(date -Iseconds) $H $L already done, skipped" >> $LOG; continue; fi
  while true; do
    t0=$(date +%s)
    echo "$(date -Iseconds) $H $L submit" >> $LOG
    "$PY" spike/perf/scripts/remote_run.py run --host-run "$H" --batch "spike/perf/dotnet/batches/$L.json" \
      --commit $COMMIT --lock-wait 0 --preflight auto --poll 60 > "$f" 2>&1
    rc=$?; t1=$(date +%s); echo "exit $rc" >> "$f"
    echo "$(date -Iseconds) $H $L exit $rc wall $((t1 - t0)) s" >> $LOG
    [ $rc -ne 75 ] && break
    rid=$(sed -n 's/^.*: started run \([0-9TZ]*-[a-z0-9]*-cs-[a-z0-9-]*\)$/\1/p' "$f" | tail -1)
    if [ -n "$rid" ]; then
      st=$(ssh -o BatchMode=yes $H "cat $RD/tmp/remote-run-$rid/status" 2>/dev/null)
      if [ "$st" = "done 75" ]; then
        ssh -o BatchMode=yes $H "rm -rf $RD/tmp/remote-run-$rid" && echo "$(date -Iseconds) $H removed own busy dir $RD/tmp/remote-run-$rid" >> $LOG
      else
        echo "$(date -Iseconds) $H busy dir $rid status '$st' not removed" >> $LOG
      fi
    fi
    mv "$f" "$f.busy-$t0"
    sleep 600
  done
  if [ $rc -ne 0 ]; then echo "$(date -Iseconds) $H $L FAILED rc $rc; driver stops" >> $LOG; exit $rc; fi
  res=$(sed -n 's/^ok *\(\/.*\.jsonl\) ([0-9]* records)$/\1/p' "$f" | tail -1)
  [ -z "$res" ] && res=$(ls -t spike/perf/results/csharp/$H/*-$L.jsonl | head -1)
  echo "$(date -Iseconds) $H $L result $res" >> $LOG
  python3 spike/perf/scripts/check_results.py "$res" > "$OUT/check-$H-$L.txt" 2>&1; echo "check_results rc $?: $(tail -1 $OUT/check-$H-$L.txt)" >> $LOG
  python3 - "$res" >> $LOG <<'PY'
import json, sys, collections
c = collections.Counter(json.loads(l)["status"] for l in open(sys.argv[1]))
print("status counts:", dict(c))
for l in open(sys.argv[1]):
    r = json.loads(l)
    if r["status"] != "ok":
        print(f"  {r['status']} {r['measurement']}/{r['variant']}/{r['lib']}/r{r['ratio']}c{r['shard_chars']}/{r['size']}/run {r['run']}/{r['metric']}: {r['reason']}")
PY
  "$PY" spike/perf/dotnet/batches/check_matrix.py results spike/perf/results/csharp --host-runs "$H" > "$OUT/matrix-$H-$L.txt" 2>&1
  echo "check_matrix rc $?: $(grep -iE 'complete|problem|cells' $OUT/matrix-$H-$L.txt | tail -3 | tr '\n' ' ')" >> $LOG
done
echo "$(date -Iseconds) $H driver finished: $*" >> $LOG
