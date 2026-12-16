"""Environment capture and version check for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-006).

Run on a host after ``source spike/perf/scripts/spike_env.sh`` and ``spike/perf/scripts/setup_skeletons.sh``:

    uv run --no-project --python "$GRAPHMGR_SPIKE_PY" spike/perf/scripts/env_capture.py [--no-write]
    uv run --no-project --python "$GRAPHMGR_SPIKE_PY" spike/perf/scripts/env_capture.py --compare FILE...

Capture mode writes ``spike/perf/results/env/<host>.json`` (unless ``--no-write``) and exits non-zero if a
version does not match ``spike/perf/versions.json``. A deviation is accepted only through a per-host entry
in ``overrides`` of versions.json (``{"<host>": [{"item": ..., "actual": ..., "reason": ...}]}``); matching
override entries are copied into the output. SQLite versions are recorded, not checked.

Compare mode checks that the given env files show identical versions and lock files on all hosts (ACC-004). An
identity key (``identity()``) that differs passes as ``OVERRIDE`` only if it is a used ``overrides`` item or listed,
with its actual value, in ``compare_overrides`` of versions.json (``{"<host>": [{"item": ..., "actual": ...,
"reason": ...}]}``, FEAT feat-5-spike-dgx2): compare-only, owner-approved, no effect on the version check or on
``params.override`` of the records; capture mode copies the host's entries into the env file (key
``compare_overrides``, written only when the host has entries).

The machine block records the architecture (``arch``), the page size, and per CPU type the CPUs with their model, part
number (aarch64) and frequency limits (``cpu.core_types``, from ``lscpu -e`` under ``LC_ALL=C``, ``/proc/cpuinfo`` and
the cpufreq files of sysfs; FEAT feat-5-spike-dgx2, REQ-008). On aarch64 ``/proc/cpuinfo`` has no model name, so
``cpu.model`` joins the model names of the core types, and with several core types the flat ``lscpu -J`` repeats its
per-type fields, so ``cores_per_socket`` is their sum.
Standard library only.
"""

import argparse
import datetime
import hashlib
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

PERF = Path(__file__).resolve().parent.parent
LOCKS = ("generator/packages.lock.json", "dotnet/packages.lock.json", "python/uv.lock")
NUGET_DIRECT = ("System.IO.Hashing", "Microsoft.Data.Sqlite", "JsonSchema.Net", "NJsonSchema", "SQLitePCLRaw.core")

# Imports every benchmark module that is installed first, so that "gil_enabled" shows whether an extension
# module re-enabled the GIL in the free-threaded build.
PY_PROBE = """
import importlib, importlib.metadata, importlib.util, json, platform, sqlite3, sys, sysconfig
MODULES = ["orjson", "xxhash", "jsonschema", "fastjsonschema", "jsonschema_rs", "watchdog.observers", "inotify_simple"]
imported = [m for m in MODULES if importlib.util.find_spec(m.split(".")[0]) and importlib.import_module(m)]
print(json.dumps({
    "executable": sys.executable,
    "version": platform.python_version(),
    "build": " ".join(platform.python_build()),
    "compiler": platform.python_compiler(),
    "free_threaded": bool(sysconfig.get_config_var("Py_GIL_DISABLED")),
    "gil_enabled": sys._is_gil_enabled(),
    "sqlite_version": sqlite3.sqlite_version,
    "imported": imported,
    "packages": {d.metadata["Name"].lower().replace("_", "-"): d.version for d in importlib.metadata.distributions()},
}))
"""


def run(cmd: list[str], cwd: Path | None = None) -> str:
    """Run a command and return its stripped stdout; raise on failure."""
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def try_run(cmd: list[str], cwd: Path | None = None) -> str | None:
    """Run a command; return stdout, or None if it fails or does not exist."""
    try:
        return run(cmd, cwd)
    except (OSError, subprocess.CalledProcessError):
        return None


def read_kv(path: str, sep: str = ":") -> dict[str, str]:
    """Read a key-value file such as /proc/meminfo or /etc/os-release."""
    result: dict[str, str] = {}
    for line in Path(path).read_text().splitlines():
        if sep in line:
            key, value = line.split(sep, 1)
            result[key.strip()] = value.strip().strip('"')
    return result


C_LOCALE = {**os.environ, "LC_ALL": "C"}


def cpu_list(cpus: list[int]) -> str:
    """CPU numbers as a list of ranges, e.g. '0-4,10-14'."""
    parts: list[str] = []
    start = prev = cpus[0]
    for c in [*cpus[1:], None]:
        if c is not None and c == prev + 1:
            prev = c
            continue
        parts.append(str(start) if start == prev else f"{start}-{prev}")
        if c is not None:
            start = prev = c
    return ",".join(parts)


def sysfs_int(path: Path) -> int | None:
    """An integer sysfs value, or None if the file does not exist."""
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def core_types() -> list[dict[str, Any]]:
    """Groups of CPUs with the same model, part number and frequency limits (kHz), in CPU order."""
    per_cpu: dict[int, dict[str, Any]] = {}
    for block in Path("/proc/cpuinfo").read_text().split("\n\n"):
        kv = {k.strip(): v.strip() for k, _, v in (line.partition(":") for line in block.splitlines())}
        if kv.get("processor", "").isdigit():
            per_cpu[int(kv["processor"])] = {"model": kv.get("model name"), "part": kv.get("CPU part")}
    out = None
    try:
        out = subprocess.run(
            ["lscpu", "-J", "-e=CPU,MODELNAME"], capture_output=True, text=True, check=True, env=C_LOCALE
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        pass
    for e in json.loads(out)["cpus"] if out else []:
        if e.get("modelname") and int(e["cpu"]) in per_cpu:
            per_cpu[int(e["cpu"])]["model"] = e["modelname"]
    groups: dict[tuple[Any, ...], list[int]] = {}
    for cpu in sorted(per_cpu):
        freq = Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq")
        key = (
            per_cpu[cpu]["model"],
            per_cpu[cpu]["part"],
            sysfs_int(freq / "cpuinfo_min_freq"),
            sysfs_int(freq / "cpuinfo_max_freq"),
        )
        groups.setdefault(key, []).append(cpu)
    return [
        {"model": m, "part": part, "cpus": cpu_list(cpus), "count": len(cpus), "min_khz": lo, "max_khz": hi}
        for (m, part, lo, hi), cpus in groups.items()
    ]


def cpu_info() -> dict[str, Any]:
    """CPU model, logical count, sockets and cores (from lscpu), hypervisor flag, core types."""
    model = next(
        (
            line.split(":", 1)[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.startswith("model name")
        ),
        None,
    )
    flags = next((line for line in Path("/proc/cpuinfo").read_text().splitlines() if line.startswith("flags")), "")
    lscpu: dict[str, str] = {}
    entries: list[dict[str, Any]] = []
    try:
        out = subprocess.run(["lscpu", "-J"], capture_output=True, text=True, check=True, env=C_LOCALE).stdout
        entries = json.loads(out)["lscpu"]
    except (OSError, subprocess.CalledProcessError):
        pass
    lscpu = {e["field"].rstrip(":"): e["data"] for e in entries}
    cores = lscpu.get("Core(s) per socket")
    per_type = [e["data"] for e in entries if e["field"] == "Core(s) per socket:"]
    if len(per_type) > 1:  # several core types (aarch64): the flat list repeats the per-type fields
        cores = str(sum(int(c) for c in per_type))
    types = core_types()
    if model is None and types:
        model = " + ".join(dict.fromkeys(t["model"] for t in types if t["model"]))
    return {
        "model": model,
        "logical_cpus": os.cpu_count(),
        "sockets": lscpu.get("Socket(s)"),
        "cores_per_socket": cores,
        "threads_per_core": lscpu.get("Thread(s) per core"),
        "numa_nodes": lscpu.get("NUMA node(s)"),
        "hypervisor_flag": " hypervisor" in flags,
        "core_types": types,
    }


def fs_info(path: Path) -> dict[str, Any]:
    """Filesystem, device and mount options of the data directory, plus free space."""
    result: dict[str, Any] = {"path": str(path)}
    out = try_run(["findmnt", "-J", "-T", str(path), "-o", "TARGET,SOURCE,FSTYPE,OPTIONS"])
    if out:
        result.update(json.loads(out)["filesystems"][0])
    usage = shutil.disk_usage(path)
    result["total_bytes"], result["free_bytes"] = usage.total, usage.free
    return result


def virt_info() -> dict[str, Any]:
    """Virtualization as seen from inside the host."""
    dmi = {}
    for key in ("sys_vendor", "product_name"):
        p = Path("/sys/class/dmi/id") / key
        dmi[key] = p.read_text().strip() if p.exists() else None
    return {"systemd_detect_virt": try_run(["systemd-detect-virt"]) or "none", **dmi}


def python_env(venv: Path) -> dict[str, Any]:
    """Interpreter and installed package versions of one skeleton environment."""
    return json.loads(run([str(venv / "bin" / "python"), "-I", "-c", PY_PROBE]))


def expected_python_packages(lock: dict[str, Any], with_extra: bool) -> dict[str, str]:
    """Package versions from uv.lock reachable from the project (with or without the "gil" extra)."""
    packages = {p["name"]: p for p in lock["package"]}
    root = next(p for p in lock["package"] if p.get("source", {}).get("virtual") == ".")
    todo = [d["name"] for d in root.get("dependencies", [])]
    if with_extra:
        todo += [d["name"] for d in root.get("optional-dependencies", {}).get("gil", [])]
    seen: dict[str, str] = {}
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen[name] = packages[name]["version"]
        todo += [d["name"] for d in packages[name].get("dependencies", [])]
    return dict(sorted(seen.items()))


def nuget_resolved(path: Path) -> dict[str, str]:
    """Resolved package versions from a packages.lock.json."""
    deps = json.loads(path.read_text())["dependencies"]
    return {name: info["resolved"] for tfm in deps.values() for name, info in sorted(tfm.items())}


class Checker:
    """Collects version checks and applies the per-host overrides."""

    def __init__(self, overrides: list[dict[str, str]]) -> None:
        self.overrides = overrides
        self.items: list[dict[str, Any]] = []
        self.used: list[dict[str, str]] = []

    def check(self, item: str, expected: Any, actual: Any) -> None:
        """Record one check; a mismatch passes only with a matching override entry."""
        ok = expected == actual
        override = None
        if not ok:
            override = next((o for o in self.overrides if o["item"] == item and o["actual"] == actual), None)
            if override:
                self.used.append(override)
        self.items.append(
            {
                "item": item,
                "expected": expected,
                "actual": actual,
                "ok": ok or override is not None,
                "override": override is not None,
            }
        )

    @property
    def passed(self) -> bool:
        """True if every check passed (directly or by override)."""
        return all(i["ok"] for i in self.items)


def capture(host: str, versions: dict[str, Any]) -> dict[str, Any]:
    """Capture the environment of this host and run the version check."""
    pins = versions["pins"]
    host_cfg = versions["hosts"][host]
    data = Path(os.environ["GRAPHMGR_SPIKE_DATA"])
    venv = Path(os.environ["GRAPHMGR_SPIKE_VENV"])
    venv_ft = Path(os.environ["GRAPHMGR_SPIKE_VENV_FT"])
    checker = Checker(versions.get("overrides", {}).get(host, []))

    checker.check("hostname", host_cfg["hostname"], socket.gethostname().split(".")[0])
    checker.check("data_dir", os.path.expanduser(host_cfg["data_dir"]), str(data))

    dotnet_path = shutil.which("dotnet")
    dotnet_sdk = run(["dotnet", "--version"], cwd=PERF)
    bench = json.loads(run(["dotnet", str(PERF / "dotnet/bin/Release/net10.0/spike-bench.dll"), "env"]))
    checker.check("dotnet_path", str(Path.home() / ".dotnet" / "dotnet"), dotnet_path)
    checker.check("dotnet_sdk", pins["dotnet_sdk"], dotnet_sdk)
    checker.check("dotnet_runtime", pins["dotnet_runtime"], bench["runtime_version"])

    uv_version = run(["uv", "--version"]).split()[1]
    checker.check("uv", pins["uv"], uv_version)

    git_path = shutil.which("git")
    git_version = run(["git", "--version"]).split()[2]
    checker.check("git", pins["git"], git_version)

    uv_lock = tomllib.loads((PERF / "python/uv.lock").read_text())
    py = python_env(venv)
    py_ft = python_env(venv_ft)
    checker.check("cpython", pins["cpython"], py["version"] + ("t" if py["free_threaded"] else ""))
    checker.check("cpython_ft", pins["cpython_ft"], py_ft["version"] + ("t" if py_ft["free_threaded"] else ""))
    checker.check("cpython_ft_gil_disabled_after_imports", False, py_ft["gil_enabled"])
    for label, env, extra in (("cpython", py, True), ("cpython_ft", py_ft, False)):
        expected = expected_python_packages(uv_lock, extra)
        actual = dict(sorted(env["packages"].items()))
        checker.check(f"{label}_packages", expected, actual)

    nuget = {lock: nuget_resolved(PERF / lock) for lock in LOCKS[:2]}
    bench_versions = {k: (v or "").split("+")[0] for k, v in bench["assemblies"].items()}
    checker.check(
        "nuget_runtime_assemblies", {k: nuget["dotnet/packages.lock.json"][k] for k in NUGET_DIRECT}, bench_versions
    )

    uname = platform.uname()
    env: dict[str, Any] = {
        "host": host,
        "hostname": socket.gethostname(),
        "captured_at": datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds"),
        "version_check": "pass" if checker.passed else "fail",
        "overrides": checker.used,
        "pins": pins,
        "machine": {
            "arch": platform.machine(),
            "page_size_bytes": os.sysconf("SC_PAGE_SIZE"),
            "cpu": cpu_info(),
            "mem_total_kib": int(read_kv("/proc/meminfo")["MemTotal"].split()[0]),
            "kernel": uname.release,
            "os": read_kv("/etc/os-release", "=").get("PRETTY_NAME"),
            "libc": " ".join(platform.libc_ver()),
            "virtualization": virt_info(),
            "data_dir": fs_info(data),
        },
        "tools": {
            "dotnet": {
                "path": dotnet_path,
                "sdk": dotnet_sdk,
                "sdks": run(["dotnet", "--list-sdks"]).splitlines(),
                "runtimes": run(["dotnet", "--list-runtimes"]).splitlines(),
            },
            "uv": {"path": shutil.which("uv"), "version": uv_version},
            "git": {
                "path": git_path,
                "version": git_version,
                "build_options": run(["git", "version", "--build-options"]).splitlines(),
            },
            "cpython": py,
            "cpython_ft": py_ft,
        },
        "dotnet_bench_env": bench,
        "nuget_packages": nuget,
        "lock_files_sha256": {lock: hashlib.sha256((PERF / lock).read_bytes()).hexdigest() for lock in LOCKS},
        "sqlite_versions": {
            "csharp_microsoft_data_sqlite": bench["sqlite_version"],
            "python_sqlite3_cpython": py["sqlite_version"],
            "python_sqlite3_cpython_ft": py_ft["sqlite_version"],
        },
        "checks": checker.items,
    }
    compare_overrides = versions.get("compare_overrides", {}).get(host, [])
    unknown = [o["item"] for o in compare_overrides if o["item"] not in identity(env)]
    if unknown:
        raise SystemExit(f"env_capture: compare_overrides of {host} name no identity key: {unknown}")
    if compare_overrides:  # evidence in the env file, placed after "overrides"
        items = list(env.items())
        at = [k for k, _ in items].index("overrides") + 1
        env = dict([*items[:at], ("compare_overrides", compare_overrides), *items[at:]])
    return env


def identity(env: dict[str, Any]) -> dict[str, Any]:
    """The part of an env record that must be identical on all hosts."""
    tools = env["tools"]
    return {
        "dotnet_sdk": tools["dotnet"]["sdk"],
        "dotnet_runtime": env["dotnet_bench_env"]["runtime_version"],
        "nuget_packages": env["nuget_packages"],
        "uv": tools["uv"]["version"],
        "cpython": tools["cpython"]["version"],
        "cpython_free_threaded": tools["cpython"]["free_threaded"],
        "cpython_ft": tools["cpython_ft"]["version"],
        "cpython_ft_free_threaded": tools["cpython_ft"]["free_threaded"],
        "cpython_build": tools["cpython"]["build"],
        "cpython_ft_build": tools["cpython_ft"]["build"],
        "cpython_packages": tools["cpython"]["packages"],
        "cpython_ft_packages": tools["cpython_ft"]["packages"],
        "git": tools["git"]["version"],
        "lock_files_sha256": env["lock_files_sha256"],
    }


def compare_allowed(env: dict[str, Any], key: str) -> bool:
    """True if the env file lists its value of an identity key in ``compare_overrides``."""
    actual = identity(env)[key]
    return any(o["item"] == key and o["actual"] == actual for o in env.get("compare_overrides", []))


def compare(files: list[str]) -> int:
    """Compare env files across hosts; differences are allowed only for items with a used override or a matching
    compare-only override (``compare_overrides``)."""
    envs = [json.loads(Path(f).read_text()) for f in files]
    result = 0
    for env in envs:
        line = f"{env['host']}: version_check={env['version_check']} overrides={[o['item'] for o in env['overrides']]}"
        if "compare_overrides" in env:
            line += f" compare_overrides={[o['item'] for o in env['compare_overrides']]}"
        print(line)
        if env["version_check"] != "pass":
            result = 1
    base = identity(envs[0])
    for env in envs[1:]:
        other = identity(env)
        overridden = {o["item"] for e in (envs[0], env) for o in e["overrides"]}
        for key in base:
            if base[key] != other[key]:
                allowed = key in overridden or compare_allowed(envs[0], key) or compare_allowed(env, key)
                print(
                    f"{'OVERRIDE' if allowed else 'MISMATCH'} {key}: {envs[0]['host']}={base[key]!r} "
                    f"{env['host']}={other[key]!r}"
                )
                if not allowed:
                    result = 1
    for key, value in base.items():
        if key in ("nuget_packages", "cpython_packages", "cpython_ft_packages"):
            continue
        print(f"  {key}: {value}")
    print("SQLite versions (recorded, not pinned):")
    for env in envs:
        print(f"  {env['host']}: {env['sqlite_versions']}")
    print("compare:", "pass" if result == 0 else "fail")
    return result


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-write", action="store_true", help="check only, do not write results/env/<host>.json")
    parser.add_argument("--compare", nargs="+", metavar="FILE", help="compare env files of several hosts")
    args = parser.parse_args()
    if args.compare:
        return compare(args.compare)

    versions = json.loads((PERF / "versions.json").read_text())
    host = os.environ.get("GRAPHMGR_SPIKE_HOST")
    if not host or "GRAPHMGR_SPIKE_DATA" not in os.environ:
        print("env_capture: source spike/perf/scripts/spike_env.sh first", file=sys.stderr)
        return 2
    env = capture(host, versions)
    for item in env["checks"]:
        flag = "ok" if item["ok"] and not item["override"] else ("OVERRIDE" if item["ok"] else "FAIL")
        shown = item["actual"] if not isinstance(item["actual"], dict) else f"{len(item['actual'])} entries"
        print(f"{flag:8} {item['item']}: {shown}")
        if not item["ok"] and isinstance(item["actual"], dict):
            print(f"         expected {item['expected']}\n         actual   {item['actual']}")
    if not args.no_write:
        out = PERF / "results" / "env" / f"{host}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(env, indent=2) + "\n")
        print(f"wrote {out}")
    print(f"version check on {host}: {env['version_check']}")
    return 0 if env["version_check"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
