"""Generate ``results/shared/RESULTS.md`` from the committed shared results (FEAT feat-3-spike-base, Task 160.100,
REQ-012, README sections 9, 12, 13, 14).

Inputs (all committed): ``results/shared/datasets.json`` (datasets and the Phase 140 hash check),
``results/shared/hash-check-final.json`` (the hash check before the final report, REQ-017),
``results/env/<host>.json``, the M7 records ``results/shared/<host-run>/*.jsonl`` (README 12.1: the newest batch
wins per configuration and size, so a partial rerun never mixes batches) and ``results/shared/report-notes.json`` (prose
that no result file can compute, per host run). Every number in the report comes from these files; the report gives no
recommendations (FEAT feat-4-spike-cmp).

The report is data-driven (FEAT feat-5-spike-dgx2, REQ-009): its host runs are those with M7 records (in the order of
``common.HOST_OF_RUN``; M0 records do not count), its hosts are the hosts of those host runs, and only their env files
are read. A host's env file, hash file or ``datasets.json`` entry alone does not change the report. A
``report-notes.json`` entry is emitted, in file order, when all its host runs are in the report.

    python3 spike/perf/scripts/make_results.py            # write results/shared/RESULTS.md
    python3 spike/perf/scripts/make_results.py --check    # exit 1 if RESULTS.md is not up to date

Standard library only.
"""

import argparse
import datetime
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from common import HOST_OF_RUN

PERF = Path(__file__).resolve().parent.parent
RESULTS = PERF / "results"
SHARED = RESULTS / "shared"
OUT = SHARED / "RESULTS.md"
NOTES = SHARED / "report-notes.json"

# Every host run in report order (README section 2); a report covers those with M7 records.
ALL_HOST_RUNS = list(HOST_OF_RUN)
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
RATIOS = [3, 5, 10]
CHANGES = [1, 100, 10000]
# M7 configurations of the README section 13 matrix: (size, shard_chars).
M7_CONFIGS = [("s1m", 2), ("s1m", 3), ("s12m", 3)]
# T7 limits in ms (README 14): status after 100 changes; add + commit (sum of medians) after 100 changes.
T7_LIMITS = {"s1m": (2000.0, 10000.0), "s12m": (5000.0, 30000.0)}
# README section 15: expected M7 time per host run.
M7_ESTIMATE_H = 2.5

Cell = tuple[str, str, int, int, str, int | None, int]  # host_run, size, ratio, chars, metric, changes, run


# -- formatting --------------------------------------------------------------------------------------------------


def group(n: int) -> str:
    """Integer with a space as thousands separator (as in the plan)."""
    return f"{n:,}".replace(",", " ")


def ms(v: float) -> str:
    """Milliseconds: two decimals below 10, one below 100, integers above."""
    if abs(v) < 10:
        return f"{v:.2f}"
    if abs(v) < 100:
        return f"{v:.1f}"
    return group(round(v))


def mb(v: float) -> str:
    """Bytes as MB (10^6), two decimals."""
    return f"{v / 1e6:,.2f}".replace(",", " ")


def kb(v: float) -> str:
    """Bytes as kB (10^3), one decimal."""
    return f"{v / 1e3:,.1f}".replace(",", " ")


def spread(values: list[float], fmt: Any) -> str:
    """min / median / max over the runs (README 9); a single run is shown alone."""
    if not values:
        return "n/a"
    if len(values) == 1:
        return fmt(values[0])
    return f"{fmt(min(values))} / {fmt(statistics.median(values))} / {fmt(max(values))}"


def words(items: list[str]) -> str:
    """'a', 'a and b', 'a, b and c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def count_word(n: int) -> str:
    """Small counts as words ('three'), larger ones as digits."""
    return NUMBER_WORDS.get(n, str(n))


def table(header: list[str], rows: list[list[str]], align: list[str] | None = None) -> list[str]:
    """A Markdown table; align holds 'l' or 'r' per column (default: first column left, others right)."""
    align = align or ["l"] + ["r"] * (len(header) - 1)
    sep = ["---:" if a == "r" else "---" for a in align]
    return ["| " + " | ".join(header) + " |", "|" + "|".join(sep) + "|"] + ["| " + " | ".join(r) + " |" for r in rows]


# -- inputs ------------------------------------------------------------------------------------------------------


def load_json(path: Path) -> Any:
    """Read a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


class M7:
    """M7 records of all host runs; the newest batch wins per configuration and size (README 12.1)."""

    def __init__(self) -> None:
        self.cells: dict[Cell, dict[str, Any]] = {}
        self.batch: dict[Cell, str] = {}
        self.files: dict[str, list[str]] = defaultdict(list)
        for hr in ALL_HOST_RUNS:
            # (size, ratio, shard_chars) -> (batch file name, its M7 records of that configuration and size)
            newest: dict[tuple[str, int, int], tuple[str, list[dict[str, Any]]]] = {}
            for path in sorted((SHARED / hr).glob("*.jsonl")):  # batch names sort by start time
                per_cfg: dict[tuple[str, int, int], list[dict[str, Any]]] = defaultdict(list)
                for line in path.read_text(encoding="utf-8").splitlines():
                    rec = json.loads(line)
                    if rec["measurement"] == "M7":
                        per_cfg[(rec["size"], rec["ratio"], rec["shard_chars"])].append(rec)
                for cfg, recs in per_cfg.items():
                    newest[cfg] = (path.name, recs)  # a later batch replaces the whole configuration and size
                if per_cfg:
                    self.files[hr].append(path.name)
            for name, recs in newest.values():
                for rec in recs:
                    key = (
                        rec["host_run"],
                        rec["size"],
                        rec["ratio"],
                        rec["shard_chars"],
                        rec["metric"],
                        rec["params"]["changes"],
                        rec["run"],
                    )
                    self.cells[key] = rec
                    self.batch[key] = name

    @property
    def host_runs(self) -> list[str]:
        """The host runs with M7 records, in report order."""
        return [hr for hr in ALL_HOST_RUNS if self.files.get(hr)]

    @property
    def hosts(self) -> list[str]:
        """The hosts of those host runs, in report order."""
        return list(dict.fromkeys(HOST_OF_RUN[hr] for hr in self.host_runs))

    def records(self, hr: str) -> list[dict[str, Any]]:
        """All counted records of a host run."""
        return [r for k, r in self.cells.items() if k[0] == hr]

    def cfg(self, hr: str, size: str, ratio: int, chars: int) -> list[dict[str, Any]]:
        """All counted records of one configuration and size."""
        return [r for k, r in self.cells.items() if k[:4] == (hr, size, ratio, chars)]

    def values(
        self, hr: str, size: str, ratio: int, chars: int, metric: str, changes: int | None = None
    ) -> list[float]:
        """Values of the ok records of one cell, over the runs."""
        out = []
        for r in self.cfg(hr, size, ratio, chars):
            if r["metric"] == metric and r["params"]["changes"] == changes and r["status"] == "ok":
                out.append(float(r["value"]))
        return out

    def blocking(self, hr: str, size: str, ratio: int, chars: int, metric: str, changes: int | None) -> str | None:
        """Status of a non-ok record that covers the cell (metric itself or ``run``), README 12.2."""
        for r in self.cfg(hr, size, ratio, chars):
            if r["status"] == "ok":
                continue
            if r["metric"] == "run" or (r["metric"] == metric and r["params"]["changes"] in (changes, None)):
                return r["status"]
        return None


# -- sections ----------------------------------------------------------------------------------------------------


def section_datasets(ds: dict[str, Any], hosts: list[str]) -> list[str]:
    """Datasets: files, bytes and lines per dataset and host of the report (datasets.json)."""
    out = [
        "## 1. Datasets",
        "",
        (
            "Source: `datasets.json` (Task 140.110; stats read from disk on every host, equal to `manifest.json`). "
            f"A value that is the same on {words(hosts)} is shown once; otherwise per host. Bytes are apparent "
            "file bytes. Digest: XXH3-64 over the sorted lines `<dataset>/<path> <xxh3-64>` of the host's hash file."
        ),
        "",
    ]

    def per_host(entry: dict[str, Any], key: str, fmt: Any) -> str:
        vals = [entry["hosts"][h][key] for h in hosts]
        if all(v == vals[0] for v in vals):
            return fmt(vals[0])
        return ", ".join(f"{h} {fmt(v)}" for h, v in zip(hosts, vals, strict=True))

    rows = []
    for name, entry in ds["datasets"].items():
        rows.append(
            [
                f"`{name}`",
                per_host(entry, "files", group),
                per_host(entry, "bytes", group),
                per_host(entry, "lines", group),
                per_host(entry, "node_shards", group),
                per_host(entry, "edge_shards", group),
                per_host(entry, "shard_lines", group),
                per_host(entry, "digest", lambda v: f"`{v}`"),
                "yes" if entry["identical"] else "no",
            ]
        )
    out += table(
        [
            "Dataset",
            "Files",
            "Bytes",
            "Lines",
            "Node shards",
            "Edge shards",
            "Entities (shard lines)",
            "Digest",
            "Identical on all hosts",
        ],
        rows,
        ["l", "r", "r", "r", "r", "r", "r", "l", "l"],
    )
    out += ["", "Totals per host:", ""]
    rows = []
    for h in hosts:
        t = ds["totals"][h]
        rows.append(
            [
                h,
                group(t["files"]),
                group(t["bytes"]),
                group(t["lines"]),
                group(t["disk_bytes"]),
                f"{t['gen_wall_s']:.0f}",
            ]
        )
    out += table(["Host", "Files", "Bytes", "Lines", "Disk use (bytes, du)", "Generation wall time (s)"], rows)
    out += ["", "Generation per dataset at s1m and s12m (one generator process per dataset, `/usr/bin/time`):", ""]
    rows = []
    for name, entry in ds["datasets"].items():
        if not name.startswith(("s1m", "s12m")):
            continue
        rows.append(
            [f"`{name}`"]
            + [f"{entry['hosts'][h]['gen_wall_s']:.1f}" for h in hosts]
            + [f"{entry['hosts'][h]['gen_peak_rss_bytes'] / 2**30:.2f}" for h in hosts]
        )
    out += table(
        ["Dataset"] + [f"Wall s {h}" for h in hosts] + [f"Peak RSS GiB {h}" for h in hosts],
        rows,
    )
    out += [
        "",
        f"Seed {ds['seed']}; generator commit `{ds['generator_commit']}`.",
        "",
    ]
    return out


def git_build(env: dict[str, Any], key: str) -> str:
    """One entry of ``git version --build-options``."""
    for opt in env["tools"]["git"]["build_options"]:
        if opt.startswith(f"{key}: "):
            return opt.split(": ", 1)[1]
    return "n/a"


def overrides_text(e: dict[str, Any]) -> str:
    """The ``overrides`` of an env file and, where it has the key, its compare-only ``compare_overrides``."""
    parts = [json.dumps(o) for o in e["overrides"]]
    parts += [f"compare-only {json.dumps(o)}" for o in e.get("compare_overrides", [])]
    return ", ".join(parts) or "none"


def section_env(envs: dict[str, dict[str, Any]], m7: M7) -> list[str]:
    """Environments per host (env/<host>.json) and the M7 git configuration per host run (records)."""
    hosts = m7.hosts

    def row(label: str, fn: Any) -> list[str]:
        return [label] + [str(fn(envs[h])) for h in hosts]

    def mach(e: dict[str, Any]) -> dict[str, Any]:
        return e["machine"]

    def cpu(e: dict[str, Any]) -> dict[str, Any]:
        return e["machine"]["cpu"]

    def dd(e: dict[str, Any]) -> dict[str, Any]:
        return e["machine"]["data_dir"]

    def py(e: dict[str, Any], build: str, pkg: str) -> str:
        return e["tools"][build]["packages"].get(pkg, "not installed")

    rows = [
        row("Captured at", lambda e: e["captured_at"]),
        row("Hostname", lambda e: f"`{e['hostname']}`"),
        row("CPU", lambda e: cpu(e)["model"]),
        row("Logical CPUs", lambda e: cpu(e)["logical_cpus"]),
        row(
            "Sockets x cores x threads",
            lambda e: f"{cpu(e)['sockets']} x {cpu(e)['cores_per_socket']} x {cpu(e)['threads_per_core']}",
        ),
        row("NUMA nodes", lambda e: cpu(e)["numa_nodes"]),
        row("RAM (MemTotal)", lambda e: f"{mach(e)['mem_total_kib'] / 2**20:.1f} GiB"),
        row("OS", lambda e: mach(e)["os"]),
        row("Kernel", lambda e: mach(e)["kernel"]),
        row("libc", lambda e: mach(e)["libc"]),
        row(
            "Virtualization",
            lambda e: (
                f"{mach(e)['virtualization']['systemd_detect_virt']} "
                f"(hypervisor flag {str(cpu(e)['hypervisor_flag']).lower()})"
            ),
        ),
        row(
            "System",
            lambda e: f"{mach(e)['virtualization']['sys_vendor']} {mach(e)['virtualization']['product_name']}",
        ),
        row("Data directory", lambda e: f"`{dd(e)['path']}`"),
        row("Mount (source on target)", lambda e: f"`{dd(e)['source']}` on `{dd(e)['target']}`"),
        row("Filesystem and options", lambda e: f"{dd(e)['fstype']} `{dd(e)['options']}`"),
        row(
            "Filesystem size / free at capture",
            lambda e: f"{dd(e)['total_bytes'] / 1e9:.0f} GB / {dd(e)['free_bytes'] / 1e9:.0f} GB",
        ),
        row("Version check", lambda e: e["version_check"]),
        row("Overrides", overrides_text),
        row(
            ".NET SDK / runtime",
            lambda e: f"{e['tools']['dotnet']['sdk']} / {e['dotnet_bench_env']['runtime_version']}",
        ),
        row("uv", lambda e: e["tools"]["uv"]["version"]),
        row("CPython (GIL)", lambda e: f"{e['tools']['cpython']['version']} ({e['tools']['cpython']['build']})"),
        row(
            "CPython (free-threaded)",
            lambda e: (
                f"{e['tools']['cpython_ft']['version']}t ({e['tools']['cpython_ft']['build']}, "
                f"GIL {'on' if e['tools']['cpython_ft']['gil_enabled'] else 'off'})"
            ),
        ),
        row("git", lambda e: f"{e['tools']['git']['version']} (`{e['tools']['git']['path']}`)"),
        row("git build: zlib", lambda e: git_build(e, "zlib")),
    ]
    for pkg in [
        "System.IO.Hashing",
        "Microsoft.Data.Sqlite",
        "SQLitePCLRaw.core",
        "JsonSchema.Net",
        "NJsonSchema",
    ]:
        rows.append(row(f"NuGet {pkg}", lambda e, p=pkg: e["nuget_packages"]["dotnet/packages.lock.json"][p]))
    for pkg in ["orjson", "xxhash", "jsonschema", "fastjsonschema", "jsonschema-rs", "watchdog", "inotify-simple"]:
        rows.append(
            row(f"Python {pkg} (GIL / ft)", lambda e, p=pkg: f"{py(e, 'cpython', p)} / {py(e, 'cpython_ft', p)}")
        )
    for lock in ["generator/packages.lock.json", "dotnet/packages.lock.json", "python/uv.lock"]:
        rows.append(row(f"SHA-256 `{lock}`", lambda e, f=lock: f"`{e['lock_files_sha256'][f][:16]}...`"))
    rows += [
        row("SQLite, C# Microsoft.Data.Sqlite", lambda e: e["sqlite_versions"]["csharp_microsoft_data_sqlite"]),
        row("SQLite, Python `sqlite3` (GIL)", lambda e: e["sqlite_versions"]["python_sqlite3_cpython"]),
        row("SQLite, Python `sqlite3` (ft)", lambda e: e["sqlite_versions"]["python_sqlite3_cpython_ft"]),
    ]
    out = [
        "## 2. Environments",
        "",
        (
            "Source: `results/env/<host>.json` (environment capture after the project skeletons existed, Task 100.160). "
            "The pinned versions are those of `spike/perf/versions.json`; the SQLite versions are recorded, not pinned."
        ),
        "",
    ]
    out += table(["Item"] + hosts, rows, ["l"] * (len(hosts) + 1))
    out += [
        "",
        "M7 git settings per host run, read from the records (`params.threads`, `params.runtime`):",
        "",
    ]
    rows = []
    for hr in m7.host_runs:
        recs = m7.records(hr)
        versions = sorted({r["params"]["runtime"]["git_version"] for r in recs})
        configs = sorted({json.dumps(r["params"]["runtime"]["git_config"], sort_keys=True) for r in recs})
        threads = sorted({r["params"]["threads"] for r in recs})
        overrides = sorted({json.dumps(r["params"]["override"]) for r in recs})
        cfg = json.loads(configs[0]) if len(configs) == 1 else {}
        special = [f"`{k}={cfg[k]}`" for k in ["core.preloadIndex", "index.threads", "pack.threads"] if k in cfg]
        rows.append(
            [
                hr,
                ", ".join(versions),
                str(len(configs)),
                ", ".join(special),
                ", ".join(str(t) for t in threads),
                ", ".join(overrides),
            ]
        )
    out += table(
        ["Host run", "git", "Distinct git configurations", "Thread settings", "`threads`", "`override`"],
        rows,
        ["l", "l", "r", "l", "r", "l"],
    )
    out += [
        "",
        (
            "All host runs share the other pinned keys (`core.fsmonitor=false`, `core.untrackedCache=false`, "
            "`feature.manyFiles=false`, `gc.auto=0`, `maintenance.auto=false`, `commit.gpgsign=false`, fixed "
            "`user.name` and `user.email`; README section 10)."
        ),
        "",
    ]
    return out


def section_hash(ds: dict[str, Any], final: dict[str, Any]) -> list[str]:
    """Both cross-host hash checks."""
    rows = []
    for label, h in [
        ("Phase 140 (Task 140.110), before the first full runs", ds["hash_check"]),
        ("Phase 160 (Task 160.100), before the final report", final),
    ]:
        rows.append(
            [
                label,
                h["time"],
                f"`{h['commit'][:12]}`",
                f"**{h['verdict']}**",
                ", ".join(h["hosts"]),
                str(h["datasets"]),
                group(h["files"]),
                group(h["bytes"]),
                str(h["problems"]),
            ]
        )
    out = [
        "## 3. Cross-host hash check (REQ-007, REQ-017)",
        "",
        (
            "`remote_run.py hashes` recomputes the XXH3-64 of every dataset file on each host under its per-host lock "
            f"and compares the {count_word(len(final['hosts']))} hash files (`hash_check.py compare`). Sources: "
            "`datasets.json` (`hash_check`) and "
            "`hash-check-final.json`."
        ),
        "",
    ]
    out += table(
        ["Check", "Time (UTC)", "Commit", "Verdict", "Hosts", "Datasets", "Files", "Bytes", "Problems"],
        rows,
        ["l", "l", "l", "l", "l", "r", "r", "r", "r"],
    )
    out += [
        "",
        (
            f"Phase 160 compute times: {', '.join(f'{h} {s} s' for h, s in final['compute_s'].items())}. The rewritten "
            f"`hashes/<host>.json` files are byte-identical to the committed ones of Phase 140 "
            f"(SHA-256 `{final['hash_files_sha256'][:16]}...` for all {count_word(len(final['hosts']))})."
        ),
        "",
    ]
    return out


def section_m7(m7: M7) -> list[str]:
    """M7 per host run, ratio and shard width."""
    out = [
        "## 4. M7 git benchmark",
        "",
        (
            "README section 10. Times in ms, cells show min / median / max over the runs (README 9); s1m: 3 runs, each "
            "with a fresh repository; s12m: the initial steps are measured once (run 1), the change steps in runs 1 to 3. "
            "MB = 10^6 bytes, kB = 10^3 bytes; `.git` sizes are apparent bytes."
        ),
        "",
        "### 4.1 Initial commit and clean status",
        "",
    ]
    rows = []
    for hr in m7.host_runs:
        for size, chars in M7_CONFIGS:
            for ratio in RATIOS:
                v = m7.values
                rows.append(
                    [
                        hr,
                        size,
                        str(ratio),
                        str(chars),
                        spread(v(hr, size, ratio, chars, "init_add"), ms),
                        spread(v(hr, size, ratio, chars, "init_commit"), ms),
                        spread(v(hr, size, ratio, chars, "status_clean"), ms),
                        spread(v(hr, size, ratio, chars, "baseline_bytes"), mb),
                    ]
                )
    out += table(
        [
            "Host run",
            "Size",
            "Ratio",
            "Width",
            "`init_add` ms",
            "`init_commit` ms",
            "`status_clean` ms",
            "`baseline_bytes` MB",
        ],
        rows,
        ["l", "l", "r", "r", "r", "r", "r", "r"],
    )
    out += [
        "",
        "### 4.2 Change steps: 1, 100 and 10 000 changes",
        "",
        (
            "`git_bytes_delta`: `.git` size after the commit minus the size after the restore (reset, reflog expire, gc) "
            "of that step (README 10, 12.2)."
        ),
        "",
    ]
    for hr in m7.host_runs:
        out += [f"#### Host run `{hr}`", ""]
        rows = []
        for size, chars in M7_CONFIGS:
            for ratio in RATIOS:
                for n in CHANGES:
                    v = m7.values
                    rows.append(
                        [
                            size,
                            str(ratio),
                            str(chars),
                            group(n),
                            spread(v(hr, size, ratio, chars, "status", n), ms),
                            spread(v(hr, size, ratio, chars, "add", n), ms),
                            spread(v(hr, size, ratio, chars, "commit", n), ms),
                            spread(v(hr, size, ratio, chars, "git_bytes_delta", n), kb),
                        ]
                    )
        out += table(
            ["Size", "Ratio", "Width", "Changes", "`status` ms", "`add` ms", "`commit` ms", "`git_bytes_delta` kB"],
            rows,
            ["l", "r", "r", "r", "r", "r", "r", "r"],
        )
        out.append("")
    out += ["### 4.3 `git gc` at s1m (after the 10 000-change commit)", ""]
    rows = []
    for hr in m7.host_runs:
        for chars in [2, 3]:
            for ratio in RATIOS:
                rows.append(
                    [
                        hr,
                        "s1m",
                        str(ratio),
                        str(chars),
                        spread(m7.values(hr, "s1m", ratio, chars, "gc"), ms),
                        spread(m7.values(hr, "s1m", ratio, chars, "gc_bytes"), mb),
                    ]
                )
    out += table(
        ["Host run", "Size", "Ratio", "Width", "`gc` ms", "`gc_bytes` MB"], rows, ["l", "l", "r", "r", "r", "r"]
    )
    out.append("")
    return out


def verdict_part(m7: M7, hr: str, size: str, ratio: int, chars: int, metrics: list[str]) -> tuple[str, float | None]:
    """Verdict input of one T7 part: ('ok', sum of medians) or (status, None)."""
    total = 0.0
    for metric in metrics:
        blocked = m7.blocking(hr, size, ratio, chars, metric, 100)
        if blocked == "failed":
            return "not measured (failed)", None
        if blocked:
            return blocked, None
        vals = m7.values(hr, size, ratio, chars, metric, 100)
        if not vals:
            return "not measured", None
        total += statistics.median(vals)
    return "ok", total


def section_t7(m7: M7) -> tuple[list[str], dict[str, int]]:
    """T7 verdict per host run, ratio and shard width (s1m and s12m), judged on medians (README 14)."""
    out = [
        "## 5. T7 verdict",
        "",
        (
            "README section 14: T7 judges M7 `status` with 100 changes (limit 2 s at s1m, 5 s at s12m) and M7 `add` + "
            "`commit` with 100 changes (sum of the medians; limit 10 s at s1m, 30 s at s12m); value = median over the "
            "runs of the cell; both parts must pass. Margin = limit minus value (ms) and value divided by limit. "
            "Verdicts: pass, fail, stopped, skipped, not measured. M7 has one variant (`git`, `lib` `none`)."
        ),
        "",
    ]
    counts: dict[str, int] = defaultdict(int)
    rows = []
    for hr in m7.host_runs:
        for size, chars in M7_CONFIGS:
            for ratio in RATIOS:
                lim_s, lim_ac = T7_LIMITS[size]
                cells = []
                verdicts = []
                for metrics, lim in [(["status"], lim_s), (["add", "commit"], lim_ac)]:
                    state, value = verdict_part(m7, hr, size, ratio, chars, metrics)
                    if value is None:
                        cells += [state, group(round(lim)), "n/a"]
                        verdicts.append(state)
                        continue
                    cells += [ms(value), group(round(lim)), f"{ms(lim - value)} ({value / lim:.3f})"]
                    verdicts.append("pass" if value <= lim else "fail")
                if all(v == "pass" for v in verdicts):
                    overall = "pass"
                elif "fail" in verdicts:
                    overall = "fail"
                else:
                    overall = next(v for v in verdicts if v != "pass")
                counts[overall] += 1
                rows.append([hr, size, str(ratio), str(chars)] + cells + [f"**{overall}**"])
    out += table(
        [
            "Host run",
            "Size",
            "Ratio",
            "Width",
            "`status` median ms",
            "Limit ms",
            "Margin ms (value/limit)",
            "`add` + `commit` ms",
            "Limit ms",
            "Margin ms (value/limit)",
            "T7",
        ],
        rows,
        ["l", "l", "r", "r", "r", "r", "r", "r", "r", "r", "l"],
    )
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    out += ["", f"Summary over {sum(counts.values())} verdicts: {summary}.", ""]
    return out, counts


def notes(all_notes: dict[str, Any], section: str, m7: M7) -> list[str]:
    """The texts of one report-notes.json section whose host runs are all in the report, in file order."""
    present = set(m7.host_runs)
    return [n["text"] for n in all_notes[section] if set(n["host_runs"]) <= present]


def section_runtime(m7: M7, all_notes: dict[str, Any]) -> list[str]:
    """Task 150.105: measured M7 time against the README section 15 estimate."""
    out = [
        "## 6. Runtime against the estimate (Task 150.105)",
        "",
        (
            f"README section 15 estimates about {M7_ESTIMATE_H} h of M7 per host run. Span = batch start (from the "
            "batch name) to the last record of the batch, so it includes the per-job repository copies and the "
            "launcher overhead."
        ),
        "",
    ]
    rows = []
    for hr in m7.host_runs:
        for name in m7.files[hr]:
            batch_recs = [r for k, r in m7.cells.items() if k[0] == hr and m7.batch[k] == name]
            if not batch_recs:
                continue  # every cell of this batch was replaced by a newer batch
            start = datetime.datetime.strptime(name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
            last = max(
                datetime.datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC)
                for r in batch_recs
            )
            span_h = (last - start).total_seconds() / 3600
            jobs = len({r["params"]["job_id"] for r in batch_recs})
            loads = [r["params"]["machine_load"]["load1"] for r in batch_recs]
            rows.append(
                [
                    hr,
                    f"`{name}`",
                    str(jobs),
                    str(len(batch_recs)),
                    f"{M7_ESTIMATE_H:.1f}",
                    f"{span_h:.2f}",
                    f"{span_h / M7_ESTIMATE_H:.2f}",
                    f"{min(loads):.2f} to {max(loads):.2f}",
                ]
            )
    out += table(
        [
            "Host run",
            "Batch file",
            "Jobs",
            "Records",
            "Estimate h",
            "Measured span h",
            "Measured / estimate",
            "`load1` before the jobs",
        ],
        rows,
        ["l", "l", "r", "r", "r", "r", "r", "r"],
    )
    for text in notes(all_notes, "runtime", m7):
        out += ["", text]
    out += [""]
    return out


def section_limits(m7: M7, envs: dict[str, dict[str, Any]], all_notes: dict[str, Any]) -> list[str]:
    """Limitations (plan Risks) and sources."""
    hosts = m7.hosts
    commits = sorted({r["params"]["bench_commit"] for r in m7.cells.values()})
    shares = sorted({r["params"]["cached_share"] for r in m7.cells.values()})
    status = defaultdict(int)
    for r in m7.cells.values():
        status[r["status"]] += 1
    files = [f"`{hr}/{n}`" for hr in m7.host_runs for n in m7.files[hr]]
    virt = {h: envs[h]["machine"]["virtualization"] for h in hosts}
    vms = [h for h in hosts if virt[h]["systemd_detect_virt"] != "none"]
    vm_text = "; ".join(
        f"{h} is a virtual machine ({virt[h]['systemd_detect_virt']}, {virt[h]['sys_vendor']}); its data directory "
        f"is on `{envs[h]['machine']['data_dir']['source']}` ({envs[h]['machine']['data_dir']['fstype']}, "
        f"`{envs[h]['machine']['data_dir']['options']}`)"
        for h in vms
    )
    zlib = ", ".join(f"{h} {git_build(envs[h], 'zlib')} (`{envs[h]['tools']['git']['path']}`)" for h in hosts)
    host_set = ",".join(hosts)
    return [
        "## 7. Limitations",
        "",
        (
            f"- {vm_text}. Disk and fsync numbers there reflect a virtual disk, and the hypervisor's page cache cannot "
            "be evicted from inside the VM. M7 runs warm only (the dataset is pre-read, `cached_share` "
            f"{', '.join(str(s) for s in shares)} in every record), so eviction does not affect these results."
        ),
        *(f"- {text}" for text in notes(all_notes, "limitations", m7)),
        (
            "- git has the same version on all hosts but different builds (system package or source build in the home "
            f"directory) and zlib versions: {zlib}; kernels and OS releases differ (section 2)."
        ),
        (
            "- At s12m the initial `add`, `commit` and clean `status` are measured once (run 1); only the change steps "
            "have three runs. `gc` is measured at s1m only."
        ),
        "- Three runs per cell (README 10); min and max show the spread, there is no further statistics.",
        (
            "- `params.machine_load` of these M7 records was read after the dataset pre-read, just before the job "
            "file was written (launcher of commit 90ea41b). Since Phase 170 the launcher reads it at the start of "
            "each job, before preparation, eviction or pre-read (README 9.3); M7 was not rerun for this."
        ),
        (
            "- The data is synthetic (README section 4); real mail data may differ in line sizes, distribution of "
            "changes over shards and compressibility, which affects `.git` sizes."
        ),
        "",
        "## 8. Sources",
        "",
        f"- M7 records ({', '.join(f'{k} {v}' for k, v in sorted(status.items()))}): " + ", ".join(files) + " under "
        "`spike/perf/results/shared/`; `bench_commit` " + ", ".join(f"`{c}`" for c in commits) + ".",
        f"- Datasets and hash checks: `datasets.json`, `hash-check-final.json`, `hashes/{{{host_set}}}.json`.",
        f"- Environments: `spike/perf/results/env/{{{host_set}}}.json`.",
        (
            "- Generated by `spike/perf/scripts/make_results.py`; the M0 records of Phase 130 in the same folders are "
            "infrastructure tests and are not reported here."
        ),
        "",
    ]


def hash_summary(ds: dict[str, Any], final: dict[str, Any], hosts: list[str]) -> str:
    """Summary text of the hash checks: the hosts with identical hashes for every dataset, and the evidence."""
    same = [h for h in hosts if all(e["identical"] and h in e["hosts"] for e in ds["datasets"].values())]
    checked = set(ds["hash_check"]["hosts"]) | set(final["hosts"])
    extra = "".join(
        f"; {h}: per-dataset `identical` flags of `datasets.json` and `hashes/{h}.json`"
        for h in same
        if h not in checked
    )
    return (
        f"Summary: {len(ds['datasets'])} datasets with identical XXH3-64 hashes on {words(same)} (cross-host hash check "
        f"{ds['hash_check']['verdict']} in Phase 140 and {final['verdict']} in Phase 160{extra})"
    )


def render() -> str:
    """The whole report."""
    ds = load_json(SHARED / "datasets.json")
    final = load_json(SHARED / "hash-check-final.json")
    all_notes = load_json(NOTES)
    m7 = M7()
    envs = {h: load_json(RESULTS / "env" / f"{h}.json") for h in m7.hosts}
    t7, counts = section_t7(m7)
    lines = [
        "# Perf Spike: Shared Results",
        "",
        (
            "FEAT feat-3-spike-base (REQ-012, Task 160.100). Generated by `spike/perf/scripts/make_results.py` from the "
            "committed result files; do not edit by hand. This report states measured facts only; recommendations "
            "belong to FEAT feat-4-spike-cmp."
        ),
        "",
        hash_summary(ds, final, m7.hosts) + "; M7 on the host runs "
        f"{', '.join(f'`{hr}`' for hr in m7.host_runs)}; T7 verdicts: "
        + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
        + ".",
        "",
    ]
    lines += section_datasets(ds, m7.hosts)
    lines += section_env(envs, m7)
    lines += section_hash(ds, final)
    lines += section_m7(m7)
    lines += t7
    lines += section_runtime(m7, all_notes)
    lines += section_limits(m7, envs, all_notes)
    return "\n".join(lines).rstrip("\n") + "\n"


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="exit 1 if RESULTS.md differs from the generated text")
    args = parser.parse_args()
    text = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"{OUT} is not up to date; run make_results.py", file=sys.stderr)
            return 1
        print(f"{OUT} is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
