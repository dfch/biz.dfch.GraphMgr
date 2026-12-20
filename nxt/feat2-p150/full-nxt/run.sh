#!/bin/bash
# Full Python host runs nxt, then nxt-w8 (Task 150.120): batches one after another (R2), committed 080a05d, shared lock.
COMMIT=080a05d; T=~/graphmgr-spike-data/tmp/feat2-p150/full-nxt
cd /home/user/src/biz.dfch.GraphMgr.tree/feat-2-spike-py || exit 1
source spike/perf/scripts/spike_env.sh >/dev/null
P="$GRAPHMGR_SPIKE_VENV/bin/python"
LABELS="py-m1 py-m1b-cpython-st-jsonschema py-m1b-cpython-st-fastjsonschema py-m1b-cpython-st-jsonschema-rs py-m1b-cpython-pp-jsonschema py-m1b-cpython-pp-fastjsonschema py-m1b-cpython-pp-jsonschema-rs py-m1b-cpython-ft-st-jsonschema py-m1b-cpython-ft-st-fastjsonschema py-m1b-cpython-ft-st-jsonschema-rs py-m1b-cpython-ft-tp-jsonschema py-m1b-cpython-ft-tp-fastjsonschema py-m1b-cpython-ft-tp-jsonschema-rs py-write py-query py-sqlite-r3 py-sqlite-r5 py-sqlite-r10"
lockfree() { flock -n ~/graphmgr-spike-data/bench.lock true; }
for HR in nxt nxt-w8; do
for L in $LABELS; do
  for attempt in $(seq 1 200); do
    until lockfree; do sleep 60; done
    echo "$HR $L attempt $attempt $(date -u +%FT%TZ)" >> $T/progress.log
    "$P" spike/perf/scripts/remote_run.py run --host-run $HR --batch spike/perf/python/batches/$L.json --commit $COMMIT --lock-wait 0 --preflight auto --poll 60 > $T/$HR-$L.out 2>&1
    rc=$?; echo "exit $rc" >> $T/$HR-$L.out
    [ $rc -ne 75 ] && break
    sleep 600
  done
  F=$(grep -oE "spike/perf/results/python/$HR/[0-9TZ]+-$L\.jsonl" $T/$HR-$L.out | tail -n 1)
  echo "$HR $L done rc=$rc $(date -u +%FT%TZ) file=$F" >> $T/progress.log
  "$P" spike/perf/scripts/check_results.py spike/perf/results/python/$HR 2>&1 | tail -n 1 >> $T/progress.log
  if [ -n "$F" ]; then
    python3 - "$F" >> $T/progress.log <<'PY'
import json, sys, collections
c = collections.Counter(); bad = collections.Counter()
for line in open(sys.argv[1]):
    r = json.loads(line); c[r["status"]] += 1
    if r["status"] != "ok": bad[(r["status"], r["measurement"], r["variant"], r["lib"], r["size"], r["reason"][:150])] += 1
print("  status", dict(c))
for k, n in sorted(bad.items()): print("  ", n, k)
PY
  fi
  # R7: nxt and nxt-w8 share the caches; delete a ratio's python caches only after nxt-w8's py-sqlite-rN.
  case "$HR $L" in "nxt-w8 py-sqlite-r"*) R=${L#py-sqlite-r}; C=~/graphmgr-spike-data/sqlite-cache/python
    ( cd $C && for d in s*-r$R-c?; do [ -e $d ] && echo "rm $C/$d $(stat -c %s $d/cache.db)"; done; rm -rf -- s10k-r$R-c? s100k-r$R-c? s1m-r$R-c? s12m-r$R-c?; ls $C ) >> $T/progress.log 2>&1;; esac
  if [ $rc -ne 0 ] || [ -z "$F" ] || grep -q '"status":"failed"' "$F"; then echo "STOP after $HR $L (rc=$rc, failed records or no result file)" >> $T/progress.log; exit 1; fi
done
done
echo "ALL DONE $(date -u +%FT%TZ)" >> $T/progress.log
