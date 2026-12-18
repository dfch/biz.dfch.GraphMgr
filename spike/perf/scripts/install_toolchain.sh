#!/usr/bin/env bash
# Install the pinned spike toolchain in the home directory (REQ-005), without administrator rights:
#   - uv into ~/.graphmgr-spike/uv/<uv>/ (download by `uname -m`: x86_64 or aarch64; checksum from versions.json)
#   - CPython <cpython> and <cpython_ft> with that uv into ~/.graphmgr-spike/python/
#   - the .NET SDK <dotnet_sdk> with dotnet-install.sh into ~/.dotnet
#   - git <git> built from source into ~/.graphmgr-spike/git/<git>/ where versions.json says "git": "build"
#     (zlib is built alongside, because the host has no zlib headers); other hosts use the system git.
# Idempotent: steps whose result already exists are skipped. Usage: spike/perf/scripts/install_toolchain.sh
set -euo pipefail

# shellcheck source=spike_env.sh
source "$(dirname "${BASH_SOURCE[0]}")/spike_env.sh"

dl() { python3 -c 'import json,sys; v=json.load(open(sys.argv[1]))["downloads"][sys.argv[2]]; print(" ".join(v) if isinstance(v, list) else v)' "$GRAPHMGR_SPIKE_PERF/versions.json" "$1"; }

mkdir -p "$GRAPHMGR_SPIKE_DATA"/{tmp,cache/uv,cache/nuget,venv} "$GRAPHMGR_SPIKE_TOOLS"
work="$(mktemp -d "$GRAPHMGR_SPIKE_DATA/tmp/install.XXXXXX")"
trap 'rm -rf "$work"' EXIT

echo "host=$GRAPHMGR_SPIKE_HOST data=$GRAPHMGR_SPIKE_DATA"

# --- uv (download selected by the machine architecture: x86_64 uses uv_url/uv_sha256, aarch64 the *_aarch64 keys)
case "$(uname -m)" in
    x86_64) uv_key_url=uv_url; uv_key_sha=uv_sha256 ;;
    aarch64) uv_key_url=uv_url_aarch64; uv_key_sha=uv_sha256_aarch64 ;;
    *) echo "unsupported architecture $(uname -m)" >&2; exit 1 ;;
esac
uv_dir="$GRAPHMGR_SPIKE_TOOLS/uv/$GRAPHMGR_SPIKE_UV_VERSION"
if [ ! -x "$uv_dir/uv" ]; then
    echo "installing uv $GRAPHMGR_SPIKE_UV_VERSION"
    mkdir -p "$work/uv"
    curl -fsSL -o "$work/uv/uv.tar.gz" "$(dl "$uv_key_url")"
    echo "$(dl "$uv_key_sha")  $work/uv/uv.tar.gz" | sha256sum -c -
    tar -xzf "$work/uv/uv.tar.gz" -C "$work/uv" --strip-components=1
    mkdir -p "$uv_dir"
    install -m 0755 "$work/uv/uv" "$work/uv/uvx" "$uv_dir/"
fi
uv --version

# --- CPython (GIL and free-threaded)
uv python install --no-bin "$GRAPHMGR_SPIKE_PY" "$GRAPHMGR_SPIKE_PY_FT"
uv python find "$GRAPHMGR_SPIKE_PY"
uv python find "$GRAPHMGR_SPIKE_PY_FT"

# --- .NET SDK
if ! "$DOTNET_ROOT/dotnet" --list-sdks 2>/dev/null | grep -q "^$GRAPHMGR_SPIKE_DOTNET_SDK "; then
    echo "installing .NET SDK $GRAPHMGR_SPIKE_DOTNET_SDK into $DOTNET_ROOT"
    curl -fsSL -o "$work/dotnet-install.sh" "$(dl dotnet_install_url)"
    bash "$work/dotnet-install.sh" --version "$GRAPHMGR_SPIKE_DOTNET_SDK" --install-dir "$DOTNET_ROOT" --no-path
fi
"$DOTNET_ROOT/dotnet" --list-sdks

# --- git
if [ "$GRAPHMGR_SPIKE_GIT_MODE" = build ]; then
    git_prefix="$GRAPHMGR_SPIKE_TOOLS/git/$GRAPHMGR_SPIKE_GIT_VERSION"
    if [ ! -x "$git_prefix/bin/git" ]; then
        echo "building git $GRAPHMGR_SPIKE_GIT_VERSION into $git_prefix"
        zlib_ok=""
        for url in $(dl zlib_urls); do
            if curl -fsSL -o "$work/zlib.tar.gz" "$url" && echo "$(dl zlib_sha256)  $work/zlib.tar.gz" | sha256sum -c -; then
                zlib_ok=1
                break
            fi
        done
        [ -n "$zlib_ok" ] || { echo "zlib download failed" >&2; exit 1; }
        curl -fsSL -o "$work/git.tar.xz" "$(dl git_url)"
        echo "$(dl git_sha256)  $work/git.tar.xz" | sha256sum -c -
        mkdir -p "$work/zlib" "$work/git"
        tar -xzf "$work/zlib.tar.gz" -C "$work/zlib" --strip-components=1
        tar -xJf "$work/git.tar.xz" -C "$work/git" --strip-components=1
        (cd "$work/zlib" && ./configure --prefix="$git_prefix/zlib" --static && make -j"$(nproc)" && make install) > "$work/zlib.log" 2>&1 \
            || { tail -40 "$work/zlib.log" >&2; exit 1; }
        # Local repositories only: no HTTPS transport (curl), no expat, no gettext, no Tcl/Tk, Perl or Python tools.
        git_make=(prefix="$git_prefix" ZLIB_PATH="$git_prefix/zlib" NO_CURL=1 NO_EXPAT=1 NO_GETTEXT=1 NO_TCLTK=1
                  NO_PERL=1 NO_PYTHON=1 NO_OPENSSL=1 INSTALL_SYMLINKS=1)
        (cd "$work/git" && make -j"$(nproc)" "${git_make[@]}" all && make "${git_make[@]}" install) > "$work/git.log" 2>&1 \
            || { tail -40 "$work/git.log" >&2; exit 1; }
    fi
fi
command -v git
git --version
echo "toolchain ok on $GRAPHMGR_SPIKE_HOST"
