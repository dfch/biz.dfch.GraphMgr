# shellcheck shell=bash
# Source this file (bash) to get the pinned spike toolchain on PATH:
#   source spike/perf/scripts/spike_env.sh
# It sets GRAPHMGR_SPIKE_HOST, GRAPHMGR_SPIKE_DATA, the tool locations and the cache locations
# from spike/perf/versions.json. Toolchains live in the home directory (REQ-005); all working
# files and the NuGet and uv caches live under the data directory (REQ-007).
#
# Layout:
#   ~/.dotnet                                  .NET SDK (dotnet-install.sh)
#   ~/.graphmgr-spike/uv/<uv>/                 pinned uv and uvx
#   ~/.graphmgr-spike/python/                  uv-managed CPython 3.14.x and 3.14.xt
#   ~/.graphmgr-spike/git/<git>/               git built from source (only where "git": "build")
#   $GRAPHMGR_SPIKE_DATA/cache/{uv,nuget}/     caches
#   $GRAPHMGR_SPIKE_DATA/venv/cpython-<ver>/   Python skeleton environments (GIL and free-threaded)
#   $GRAPHMGR_SPIKE_DATA/tmp/                  temporary files

GRAPHMGR_SPIKE_PERF="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export GRAPHMGR_SPIKE_PERF

# One line per value: host, data_dir, git mode, uv, git, cpython, cpython_ft, dotnet_sdk.
mapfile -t _gs_vals < <(python3 - "$GRAPHMGR_SPIKE_PERF/versions.json" "${GRAPHMGR_SPIKE_HOST:-}" <<'EOF'
import json, os, socket, sys
d = json.load(open(sys.argv[1]))
host = sys.argv[2]
if not host:
    short = socket.gethostname().split(".")[0]
    host = next((k for k, v in d["hosts"].items() if v["hostname"] == short), "")
if host not in d["hosts"]:
    sys.exit(f"spike_env: unknown host {host!r}; set GRAPHMGR_SPIKE_HOST to one of {sorted(d['hosts'])}")
h, p = d["hosts"][host], d["pins"]
for v in (host, os.path.expanduser(h["data_dir"]), h["git"], p["uv"], p["git"], p["cpython"], p["cpython_ft"], p["dotnet_sdk"]):
    print(v)
EOF
)
if [ "${#_gs_vals[@]}" -ne 8 ]; then
    echo "spike_env: could not read versions.json" >&2
    unset _gs_vals
    return 1 2>/dev/null || exit 1
fi

export GRAPHMGR_SPIKE_HOST="${_gs_vals[0]}"
export GRAPHMGR_SPIKE_DATA="${GRAPHMGR_SPIKE_DATA:-${_gs_vals[1]}}"
export GRAPHMGR_SPIKE_GIT_MODE="${_gs_vals[2]}"
export GRAPHMGR_SPIKE_UV_VERSION="${_gs_vals[3]}"
export GRAPHMGR_SPIKE_GIT_VERSION="${_gs_vals[4]}"
export GRAPHMGR_SPIKE_PY="${_gs_vals[5]}"
export GRAPHMGR_SPIKE_PY_FT="${_gs_vals[6]}"
export GRAPHMGR_SPIKE_DOTNET_SDK="${_gs_vals[7]}"
unset _gs_vals

export GRAPHMGR_SPIKE_TOOLS="$HOME/.graphmgr-spike"

# .NET
export DOTNET_ROOT="$HOME/.dotnet"
export DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_NOLOGO=1
export DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
export DOTNET_CLI_DO_NOT_USE_MSBUILD_SERVER=1
export MSBUILDDISABLENODEREUSE=1
export NUGET_PACKAGES="$GRAPHMGR_SPIKE_DATA/cache/nuget/packages"
export NUGET_HTTP_CACHE_PATH="$GRAPHMGR_SPIKE_DATA/cache/nuget/http"
export NUGET_PLUGINS_CACHE_PATH="$GRAPHMGR_SPIKE_DATA/cache/nuget/plugins"

# uv and Python
export UV_CACHE_DIR="$GRAPHMGR_SPIKE_DATA/cache/uv"
export UV_PYTHON_INSTALL_DIR="$GRAPHMGR_SPIKE_TOOLS/python"
export UV_PYTHON_PREFERENCE=only-managed
export GRAPHMGR_SPIKE_VENV="$GRAPHMGR_SPIKE_DATA/venv/cpython-$GRAPHMGR_SPIKE_PY"
export GRAPHMGR_SPIKE_VENV_FT="$GRAPHMGR_SPIKE_DATA/venv/cpython-$GRAPHMGR_SPIKE_PY_FT"

export TMPDIR="$GRAPHMGR_SPIKE_DATA/tmp"

_gs_path="$GRAPHMGR_SPIKE_TOOLS/uv/$GRAPHMGR_SPIKE_UV_VERSION:$DOTNET_ROOT"
if [ "$GRAPHMGR_SPIKE_GIT_MODE" = build ]; then
    _gs_path="$GRAPHMGR_SPIKE_TOOLS/git/$GRAPHMGR_SPIKE_GIT_VERSION/bin:$_gs_path"
fi
case ":$PATH:" in
    *":$_gs_path:"*) ;;
    *) export PATH="$_gs_path:$PATH" ;;
esac
unset _gs_path
