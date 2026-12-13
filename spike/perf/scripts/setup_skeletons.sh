#!/usr/bin/env bash
# Build or install the locked project skeletons on this host (REQ-015, ACC-012):
#   - generator/ and dotnet/: dotnet restore --locked-mode, then dotnet build -c Release
#   - python/: one environment per interpreter under $GRAPHMGR_SPIKE_DATA/venv/, binary-only, from uv.lock;
#     the GIL build gets the "gil" extra (packages without a cp314t wheel), the free-threaded build does not.
# Fails if a lock file would have to change. Prints the SHA-256 of every lock file at the end.
# Usage: spike/perf/scripts/setup_skeletons.sh
set -euo pipefail

# shellcheck source=spike_env.sh
source "$(dirname "${BASH_SOURCE[0]}")/spike_env.sh"
mkdir -p "$TMPDIR"
cd "$GRAPHMGR_SPIKE_PERF"

for proj in generator/Generator.csproj dotnet/Bench.csproj; do
    echo "== dotnet $proj"
    dotnet restore --locked-mode "$proj"
    dotnet build -c Release --no-restore -nologo -v quiet "$proj"
done
dotnet dotnet/bin/Release/net10.0/spike-bench.dll env

# Imports that must work in each environment; orjson only where the "gil" extra is installed.
smoke='import sys, sqlite3, xxhash, jsonschema, fastjsonschema, jsonschema_rs, watchdog, inotify_simple
mods = ["xxhash", "jsonschema", "fastjsonschema", "jsonschema_rs", "watchdog", "inotify_simple"]
if sys.argv[1] == "gil":
    import orjson
    mods.append("orjson")
print(sys.version.split()[0], "gil_enabled=%s" % sys._is_gil_enabled(), "sqlite=%s" % sqlite3.sqlite_version, "ok:", " ".join(mods))'

echo "== python $GRAPHMGR_SPIKE_PY (GIL) -> $GRAPHMGR_SPIKE_VENV"
UV_PROJECT_ENVIRONMENT="$GRAPHMGR_SPIKE_VENV" \
    uv sync --project python --locked --no-build --python "$GRAPHMGR_SPIKE_PY" --extra gil
"$GRAPHMGR_SPIKE_VENV/bin/python" -I -c "$smoke" gil

echo "== python $GRAPHMGR_SPIKE_PY_FT (free-threaded) -> $GRAPHMGR_SPIKE_VENV_FT"
UV_PROJECT_ENVIRONMENT="$GRAPHMGR_SPIKE_VENV_FT" \
    uv sync --project python --locked --no-build --python "$GRAPHMGR_SPIKE_PY_FT"
"$GRAPHMGR_SPIKE_VENV_FT/bin/python" -I -c "$smoke" ft

echo "== lock files"
sha256sum generator/packages.lock.json dotnet/packages.lock.json python/uv.lock
echo "skeletons ok on $GRAPHMGR_SPIKE_HOST"
