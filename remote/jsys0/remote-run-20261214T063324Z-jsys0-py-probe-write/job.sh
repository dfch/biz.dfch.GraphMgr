D="$HOME"/graphmgr-spike-data
set -uo pipefail
RUN="$D/tmp/remote-run-20261214T063324Z-jsys0-py-probe-write"
echo waiting-lock > "$RUN/status"
exec 9>"$D/bench.lock"
if ! flock -n 9; then echo "lock $D/bench.lock is held; waiting" >&2; flock -w 0 9 || { echo 'lock busy' >&2; echo "done 75" > "$RUN/status"; exit 75; }; fi
echo running > "$RUN/status"
echo "lock held: $D/bench.lock (pid $$, $(date -u +%FT%TZ))"
cd "$D/checkout/014443f18442495435f389b1a5319d482cb0cd08"
export GRAPHMGR_SPIKE_HOST=jsys0
source spike/perf/scripts/spike_env.sh
echo "GRAPHMGR_SPIKE_DATA=$GRAPHMGR_SPIKE_DATA"
finish() { echo "done $1" > "$RUN/status"; exit "$1"; }
if [ ! -e .spike-setup-ok ]; then
    echo "building the skeletons of this checkout (setup_skeletons.sh)"
    mkdir -p "$D/tmp"; spike/perf/scripts/setup_skeletons.sh > "$D/tmp/setup-$$.log" 2>&1 || { tail -20 "$D/tmp/setup-$$.log"; finish 10; }
    rm -f "$D/tmp/setup-$$.log"; touch .spike-setup-ok
fi
uv run --no-project --python "$GRAPHMGR_SPIKE_PY" spike/perf/scripts/env_capture.py --no-write > "$RUN/env_check.log" 2>&1 || { cat "$RUN/env_check.log"; finish 11; }
tail -1 "$RUN/env_check.log"
"$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/launcher.py "$RUN/batch.json" --results-dir "$RUN/results" 
finish $?
