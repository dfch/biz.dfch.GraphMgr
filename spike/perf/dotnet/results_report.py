"""Generate ``spike/perf/results/csharp/RESULTS.md`` from the committed C# results (FEAT feat-1-spike-cs, Task 160.100,
REQ-010, ACC-007; spike/perf/README.md sections 2, 11, 12, 13, 14).

Inputs (all committed): the records ``results/csharp/<host-run>/*.jsonl`` (README 12.1: per host run, configuration
and size only the newest batch counts, so a partial rerun never mixes batches), ``results/csharp/hash-check-final.json``
(the cross-host hash check before this report), ``results/csharp/hash-check-final-dgx2.json`` (the four-host check
before the report with the host run ``dgx2``, FEAT feat-5-spike-dgx2; read only when ``dgx2`` records exist),
``results/shared/hash-check-final.json`` (the check of FEAT feat-3-spike-base, for comparison),
``results/env/<host>.json`` and, for one cross-reference (the M6 tail of section 6.10), the Python records
``results/python/<host-run>/*.jsonl``. A few facts come from the plan or from the local job logs, which are not
committed; they are constants below (``LOG_FACTS``, ``SQLITE_PROJECTION_H``, ``DIAG_X925_A725``, ``WATCHDOG_DGX2``)
and the report names their source. The report
gives measured facts and threshold verdicts, no recommendations (FEAT feat-4-spike-cmp).

The host runs are those with C# records (in the order of ``common.HOST_OF_RUN``), the hosts are the hosts of those
host runs, and only their env files are read (FEAT feat-5-spike-dgx2, REQ-009); a host's env file alone does not
change the report. Virtual machines are the hosts whose env file shows a ``systemd_detect_virt`` other than ``none``.
A host run with partial data (only some of its batches) gives ``n/a`` or ``-`` where a value is missing.

    python3 spike/perf/dotnet/results_report.py            # write results/csharp/RESULTS.md
    python3 spike/perf/dotnet/results_report.py --check    # exit 1 if RESULTS.md is not up to date

Cross-language coupling (FEAT feat-5-spike-dgx2): section 6.10 reads the Python records of the same host runs for the
M6 tail, and ``python/make_results.py`` reads these C# records for its M3 and M6 cross-references. So a new or changed
Python result file can make this ``--check`` fail (and a C# result file the Python one); after any result change run
the ``--check`` of both generators.

Standard library only; the formatting helpers come from ``scripts/make_results.py`` (FEAT feat-3-spike-base).
"""

import argparse
import datetime
import json
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PERF = HERE.parent
sys.path.insert(0, str(PERF / "scripts"))

from common import HOST_OF_RUN
from make_results import count_word, group, load_json, ms, table, words

RESULTS = PERF / "results"
CSHARP = RESULTS / "csharp"
OUT = CSHARP / "RESULTS.md"

# README 2: the host runs with C# records, in report order, and their hosts.
HOST_RUNS = [hr for hr in HOST_OF_RUN if any((CSHARP / hr).glob("*.jsonl"))]
HOSTS = list(dict.fromkeys(HOST_OF_RUN[hr] for hr in HOST_RUNS))
SIZES = ["s10k", "s100k", "s1m", "s12m"]
BIG = ["s1m", "s12m"]
RATIOS = [3, 5, 10]
WIDTHS = [2, 3]
LOAD_VARIANTS = ["st", "par", "par-sgc"]
LIBS = ["jsonschema-net", "njsonschema"]
SQLITE = ["sqlite-mem", "sqlite-file"]
QUERIES = ["neighbours", "hop2", "hop3"]
CHANGES = [1, 10, 100]
GIB = 2**30
MODELS = ["(a)", "(b)", "(c)", "cache options", "information (M1b)", "all"]

# README 14: limits per size; T1 in ms, T2 in bytes, T3 to T6 in ms.
LIMITS = {
    "T1": {"s1m": 10_000.0, "s12m": 60_000.0},
    "T2": {"s1m": 2.0 * GIB, "s12m": 16.0 * GIB},
    "T3": {"s1m": 20.0, "s12m": 50.0},
    "T4": {"s1m": 1.0, "s12m": 5.0},
    "T5": {"s1m": 50.0, "s12m": 500.0},
    "T6": {"s1m": 2.0, "s12m": 2.0},
}

# Facts that are not in the records. Source: the job logs under results/csharp/<host-run>/logs/ (not committed, as
# in FEAT feat-3-spike-base), counted on 2026-12-15 over the `cs-write` batch of every host run, and the plan
# (Decisions Made, Phases 130 and 145); `dgx2` counted the same way on 2026-12-19 over its `cs-write` batch
# 20261217T115416Z (FEAT feat-5-spike-dgx2, Task 190.120; the same count reproduces the x86 values). Per host run: M4c
# jobs (48 measured runs plus 12 warm-ups), the watcher's InternalBufferSize, matched events (all `Renamed`), ignored
# events (all on `.tmp` files) and `Error` events.
LOG_FACTS: dict[str, dict[str, int]] = {
    "nxt": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 15392, "errors": 0},
    "nxt-w8": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 15519, "errors": 0},
    "jsys0": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 16587, "errors": 0},
    "jsys1": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 16808, "errors": 0},
    "dgx2": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 14591, "errors": 0},
}

# Linear projection of quick summary (a) for the `cs-sqlite` batch in hours; not in the records. x86 hosts: plan,
# Updates of 2026-12-15, quick summary (b) (`nxt-w8` had no projection of its own). `dgx2`: the linear projection of
# quick summary (a), Task 170.120 of FEAT feat-5-spike-dgx2 (before the per-batch scaling to 5.94 to 6.51 h): 4.30 h
# = s10k 0.05 + s100k 0.12 + s1m 0.52 + s12m 3.61 h; recorded in that plan by the correction note of Task 195.160
# (Updates of Phase 195) and in its Decisions Made of 2026-12-19 19:00; measured 6.56 h, factor 1.53.
SQLITE_PROJECTION_H = {"nxt": 4.84, "jsys0": 5.56, "jsys1": 10.25, "dgx2": 4.30}
SQLITE_PROJECTION_SRC = {
    "nxt": "plan, Task 150.118",
    "jsys0": "plan, Task 150.118",
    "jsys1": "plan, Task 150.118",
    "dgx2": "plan of FEAT feat-5-spike-dgx2, Task 170.120, linear projection (Task 195.160)",
}

# Untimed diagnostic outside the matrix on dgx2 (FEAT feat-5-spike-dgx2, REQ-018, Task 170.145, Updates of 2026-12-17
# 23:27; information only, no record under results/): one C# M1 `st` warm job on s1m-r5-c3 started by hand with
# `taskset -c <core>`, 8 measured runs per core type. Median and range of `t1` in ms.
DIAG_X925_A725 = {
    "dataset": "s1m-r5-c3",
    "cell": ("s1m", 5, 3),
    "X925": {"cores": "7, 17", "max_ghz": 3.9, "t1": (1786, 1684, 1882)},
    "A725": {"cores": "2, 12", "max_ghz": 2.81, "t1": (3420, 3283, 3598)},
    "factor": 1.92,  # A725 / X925 of the median `t1`, as computed in the plan from the unrounded values
}

# Accepted deviation of the memory watchdog test on dgx2 (FEAT feat-5-spike-dgx2, ACC-004, owner decision of
# 2026-12-16 19:51); quoted from the plan, not in the records.
WATCHDOG_DGX2 = (
    "the cost-control test `large` of `scripts/test_memwatch.py` fails on dgx2 (accepted deviation, plan of FEAT "
    "feat-5-spike-dgx2, ACC-004): a full PSS sample costs about 1.8 ms per GiB there (nxt about 16 ms, jsys0 about "
    "6 ms), so the 10 % budget spaces the full samples only from about 5.5 GiB per process tree, and below that every "
    "100 ms poll takes one. The other four tests pass and the forced stop works; stop decisions are unchanged, and the "
    "PSS peaks of `dgx2` (section 6.6) are sampled more often than on the x86 hosts."
)
# The commit reviewed after FEAT feat-1-spike-cs (review findings of section 9).
REVIEW_COMMIT = "d84fe46"
# Diff of a later `bench_commit` against REVIEW_COMMIT in the measured C# code; not in the records, so quoted with its
# source. f3bb984: `git diff --stat d84fe46 f3bb984 -- 'spike/perf/dotnet/*.cs'` changes `Posix.cs` only (plan of FEAT
# feat-5-spike-dgx2, Task 190.110, ACC-010; the REQ-010 change for linux-arm64). The report names the `bench_commit`
# values from the records and quotes this note only for a commit listed here.
BENCH_DIFF = {
    "f3bb984": (
        "`Posix.cs` only (`git diff d84fe46 f3bb984 -- 'spike/perf/dotnet/*.cs'`, plan of FEAT feat-5-spike-dgx2, "
        "Task 190.110 and ACC-010; REQ-010)"
    ),
}
MUCH_WEAKER = 0.5  # section 6.10: "much weaker" = below this share of the lowest value of the other host runs
STAT_BYTES = {"x86_64": 144, "aarch64": 128}  # sizeof(struct stat) of glibc (plan of FEAT feat-5-spike-dgx2, REQ-010)
CET = datetime.timezone(datetime.timedelta(hours=1), "CET")  # local time of the hosts; all runs were in December

Series = tuple[str | None, int | None, bool | None, str | None, str | None]  # cache, changes, fsync, kind, query
NO_SERIES: Series = (None, None, None, None, None)


# -- formatting --------------------------------------------------------------------------------------------------


def sec(v: float) -> str:
    """Milliseconds as seconds: three decimals below 1 s, two below 100 s, one above."""
    s = v / 1000
    if abs(s) < 1:
        return f"{s:.3f}"
    if abs(s) < 100:
        return f"{s:.2f}"
    return f"{s:.1f}"


def gib(v: float) -> str:
    """Bytes as GiB, two decimals (three below 0.1 GiB)."""
    g = v / GIB
    return f"{g:.3f}" if abs(g) < 0.1 else f"{g:.2f}"


def kib(v: float) -> str:
    """Bytes as KiB, integer with a space as thousands separator."""
    return group(round(v / 2**10))


def mib(v: float) -> str:
    """Bytes as MiB, one decimal."""
    return f"{v / 2**20:,.1f}".replace(",", " ")


def lat(v: float) -> str:
    """Latency in ms: three decimals below 1 ms, else as ``ms``."""
    return f"{v:.3f}" if abs(v) < 1 else ms(v)


def med_spread(values: list[float], fmt: Callable[[float], str]) -> str:
    """Median [min, max] over the runs (README 9); one run alone; ``-`` when there is no value."""
    if not values:
        return "-"
    if len(values) == 1:
        return fmt(values[0])
    return f"{fmt(statistics.median(values))} [{fmt(min(values))}, {fmt(max(values))}]"


def ratio_of(a: float | None, b: float | None) -> float | None:
    """a / b, or None when a value is missing or b is 0 (a host run with partial data)."""
    return a / b if a is not None and b else None


def num_na(v: float | None, fmt: Callable[[float], str] = lambda v: f"{v:.2f}") -> str:
    """``fmt(v)`` or ``n/a`` for a missing value (a host run with partial data)."""
    return fmt(v) if v is not None else "n/a"


def factor(a: float | None, b: float | None) -> str:
    """a / b with two decimals, ``-`` if not available."""
    if a is None or b is None or b == 0:
        return "-"
    return f"{a / b:.2f}"


def vm_hosts(envs: dict[str, dict[str, Any]]) -> list[str]:
    """The hosts of the report that are virtual machines (``results/env/<host>.json``)."""
    return [h for h in HOSTS if envs[h]["machine"]["virtualization"]["systemd_detect_virt"] != "none"]


def runs_on(hosts: list[str]) -> list[str]:
    """The host runs of the report on the given hosts."""
    return [hr for hr in HOST_RUNS if HOST_OF_RUN[hr] in hosts]


# -- inputs ------------------------------------------------------------------------------------------------------


def series_of(rec: dict[str, Any]) -> Series:
    p = rec["params"]
    return (p["cache"], p["changes"], p["fsync"], p["kind"], p["query"])


def config_measurement(rec: dict[str, Any]) -> str:
    """The measurement of the job that wrote the record (M2 comes from the M1 warm job, README 10)."""
    return "M1" if rec["measurement"] == "M2" else rec["measurement"]


class Results:
    """All C# records; per host run, configuration and size only the newest batch counts (README 12.1)."""

    def __init__(self) -> None:
        self.vals: dict[tuple[Any, ...], list[float]] = defaultdict(list)
        self.bad: list[dict[str, Any]] = []
        self.status: dict[str, Counter[str]] = defaultdict(Counter)
        self.files: dict[str, list[str]] = defaultdict(list)
        self.records = 0
        self.superseded = 0
        self.jobs: dict[str, dict[str, Any]] = {}
        self.batch_recs: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self.params: dict[str, set[str]] = defaultdict(set)
        for hr in HOST_RUNS:
            newest: dict[tuple[Any, ...], tuple[str, list[dict[str, Any]]]] = {}
            for path in sorted((CSHARP / hr).glob("*.jsonl")):  # batch names sort by start time
                self.files[hr].append(path.name)
                per_cfg: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
                for line in path.read_text(encoding="utf-8").splitlines():
                    rec = json.loads(line)
                    cfg = (config_measurement(rec), rec["variant"], rec["lib"], rec["ratio"], rec["shard_chars"])
                    per_cfg[cfg + (rec["size"],)].append(rec)
                for key, recs in per_cfg.items():
                    if key in newest:
                        self.superseded += len(newest[key][1])
                    newest[key] = (path.name, recs)
            for name, recs in newest.values():
                for rec in recs:
                    self.add(hr, name, rec)

    def add(self, hr: str, batch: str, rec: dict[str, Any]) -> None:
        p = rec["params"]
        self.records += 1
        self.status[hr][rec["status"]] += 1
        self.batch_recs[(hr, batch)].append(rec)
        key = (hr, rec["measurement"], rec["variant"], rec["lib"], rec["size"], rec["ratio"], rec["shard_chars"])
        if rec["status"] == "ok":
            self.vals[key + (rec["metric"],) + series_of(rec)].append(float(rec["value"]))
        else:
            self.bad.append(rec)
        job = self.jobs.setdefault(
            p["job_id"],
            {
                "hr": hr,
                "batch": batch,
                "measurement": config_measurement(rec),
                "variant": rec["variant"],
                "lib": rec["lib"],
                "size": rec["size"],
                "ratio": rec["ratio"],
                "chars": rec["shard_chars"],
                "cache": p["cache"],
                "changes": p["changes"],
                "peak_pss": p["peak_pss_bytes"],
                "limit": p["limit_bytes"],
                "load1": p["machine_load"]["load1"],
                "first": rec["timestamp"],
                "last": rec["timestamp"],
            },
        )
        job["first"] = min(job["first"], rec["timestamp"])
        job["last"] = max(job["last"], rec["timestamp"])
        rt = p["runtime"]
        self.params[f"{hr} runtime_version"].add(rt["runtime_version"])
        self.params[f"{hr} processor_count"].add(str(rt["processor_count"]))
        self.params[f"{hr} gc_no_affinitize"].add(json.dumps(rt["gc_no_affinitize"]))
        self.params[f"{hr} tiered"].add(
            " / ".join(json.dumps(rt[k]) for k in ["tiered_compilation", "tiered_pgo", "ready_to_run"])
        )
        self.params[f"{hr} gc_concurrent"].add(json.dumps(rt["gc_concurrent"]))
        self.params[f"{hr} threads {rec['variant']}"].add(str(p["threads"]))
        self.params[f"{hr} gc {rec['variant']}"].add(p["gc"])
        self.params["bench_commit"].add(p["bench_commit"])
        self.params[f"{hr} bench_commit"].add(p["bench_commit"])
        self.params["override"].add(json.dumps(p["override"]))
        if p["sqlite_version"] is not None:
            self.params["sqlite_version"].add(p["sqlite_version"])

    def v(
        self,
        hr: str,
        m: str,
        var: str,
        lib: str,
        size: str,
        ratio: int,
        chars: int,
        metric: str,
        series: Series = NO_SERIES,
    ) -> list[float]:
        """Values of the ok records of one cell over the runs."""
        return self.vals.get((hr, m, var, lib, size, ratio, chars, metric) + series, [])

    def med(self, *args: Any, **kw: Any) -> float | None:
        vals = self.v(*args, **kw)
        return statistics.median(vals) if vals else None

    def state(
        self,
        hr: str,
        m: str,
        var: str,
        lib: str,
        size: str,
        ratio: int,
        chars: int,
        metric: str,
        series: Series = NO_SERIES,
    ) -> tuple[str, float | None]:
        """('ok', median) or the verdict word of a covering non-ok record (README 12.2, 14)."""
        vals = self.v(hr, m, var, lib, size, ratio, chars, metric, series)
        if vals:
            return "ok", statistics.median(vals)
        for r in self.bad:
            same = (r["host_run"], r["variant"], r["lib"], r["size"], r["ratio"], r["shard_chars"]) == (
                hr,
                var,
                lib,
                size,
                ratio,
                chars,
            )
            meas = r["measurement"] == m or (m == "M2" and r["measurement"] == "M1" and r["params"]["cache"] == "warm")
            if same and meas and (r["metric"] == "run" or r["metric"] == metric):
                return ("not measured (failed)" if r["status"] == "failed" else r["status"]), None
        return "not measured", None


def cache(c: str) -> Series:
    return (c, None, None, None, None)


def cache_changes(c: str, n: int) -> Series:
    return (c, n, None, None, None)


def kind_s(k: str, fsync: bool | None = None) -> Series:
    return (None, None, fsync, k, None)


def query_s(q: str) -> Series:
    return (None, None, None, None, q)


# -- section: sources, runtime and completeness ------------------------------------------------------------------


def section_sources(res: Results, envs: dict[str, dict[str, Any]]) -> list[str]:
    out = [
        "## 1. Sources, runtime and completeness",
        "",
        (
            "Records: the result files `results/csharp/<host-run>/*.jsonl` (README 12.1), "
            f"{group(res.records)} records in {sum(len(f) for f in res.files.values())} files, "
            f"{group(res.superseded)} superseded by newer batches. `bench_commit`: "
            + ", ".join(f"`{c[:12]}`" for c in sorted(res.params["bench_commit"]))
            + "; `override`: "
            + ", ".join(f"`{o}`" for o in sorted(res.params["override"]))
            + "."
        ),
        "",
        "Records per status and host run:",
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        st = res.status[hr]
        rows.append(
            [hr, str(len(res.files[hr]))]
            + [group(st.get(s, 0)) for s in ["ok", "stopped", "skipped", "failed"]]
            + [group(sum(st.values()))]
        )
    out += table(["Host run", "Files", "ok", "stopped", "skipped", "failed", "Total"], rows)
    out += [
        "",
        (
            "Completeness (ACC-002, ACC-008): `spike/perf/dotnet/batches/check_matrix.py results "
            "spike/perf/results/csharp` expands the `csharp` rows of README 13 and checks every cell and the `params` "
            "values; `scripts/check_results.py spike/perf/results/csharp` checks schema and vocabulary. Both run on "
            "this data before the report (plan, Task 160.100) and are not repeated by this script."
        ),
        "",
        "Runtime settings per host run, read from the records (`params.runtime`, `params.threads`, `params.gc`):",
        "",
    ]
    rows = []
    for hr in HOST_RUNS:

        def one(k: str, hr: str = hr) -> str:
            return ", ".join(sorted(res.params[f"{hr} {k}"]))

        rows.append(
            [
                hr,
                one("runtime_version"),
                one("processor_count"),
                one("gc_no_affinitize"),
                one("gc_concurrent"),
                one("tiered"),
                one("threads st"),
                one("threads par"),
                one("threads par-sgc"),
                f"{one('gc st')} / {one('gc par')} / {one('gc par-sgc')}",
            ]
        )
    out += table(
        [
            "Host run",
            ".NET runtime",
            "`processor_count`",
            "`gc_no_affinitize`",
            "`gc_concurrent`",
            "Tiered / PGO / R2R",
            "`threads` `st`",
            "`threads` `par`",
            "`threads` `par-sgc`",
            "`gc` `st` / `par` / `par-sgc`",
        ],
        rows,
        ["l"] * 10,
    )
    pk = envs[HOSTS[0]]["nuget_packages"]["dotnet/packages.lock.json"]
    out += [
        "",
        (
            "Packages (`dotnet/packages.lock.json`, the same on every host, `results/env/<host>.json`): "
            + ", ".join(
                f"{p} {pk[p]}"
                for p in ["System.IO.Hashing", "Microsoft.Data.Sqlite", "SQLitePCLRaw.core", "JsonSchema.Net"]
            )
            + f", NJsonSchema {pk['NJsonSchema']}. SQLite in the records (`params.sqlite_version`): "
            + ", ".join(sorted(res.params["sqlite_version"]))
            + ". `sqlite-mem` and `sqlite-file` use workstation GC; the SQLite variants have `threads` 1."
        ),
        "",
        (
            "Hosts (`results/env/<host>.json`): "
            + "; ".join(
                f"{h} {envs[h]['machine']['cpu']['model']}, {envs[h]['machine']['cpu']['logical_cpus']} logical CPUs, "
                f"{envs[h]['machine']['mem_total_kib'] / 2**20:.0f} GiB, {envs[h]['machine']['libc']}"
                for h in HOSTS
            )
            + (
                ". `nxt` and `nxt-w8` run on nxt (`nxt-w8`: `DOTNET_PROCESSOR_COUNT=8`, `DOTNET_GCNoAffinitize=1`)."
                if {"nxt", "nxt-w8"} <= set(HOST_RUNS)
                else "."
            )
        ),
        "",
    ]
    return out


def section_runs(res: Results) -> list[str]:
    """Batch wall time (batch start to last record) and machine load per batch."""
    out = [
        "## 2. Runs",
        "",
        (
            "Span = batch start (from the batch name) to the last record of the batch; it includes warm-ups, "
            "preparation, eviction and the launcher. `load1` = `params.machine_load.load1` before each job (mean and "
            "maximum over the jobs that wrote records). Peak PSS = maximum `params.peak_pss_bytes` over the jobs."
        ),
        "",
    ]
    rows = []
    totals: dict[str, float] = defaultdict(float)
    for hr in HOST_RUNS:
        for name in res.files[hr]:
            recs = res.batch_recs.get((hr, name), [])
            if not recs:
                continue
            start = datetime.datetime.strptime(name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
            last = max(parse_ts(r["timestamp"]) for r in recs)
            span = (last - start).total_seconds() / 3600
            totals[hr] += span
            jobs = [j for j in res.jobs.values() if j["hr"] == hr and j["batch"] == name]
            loads = [j["load1"] for j in jobs]
            rows.append(
                [
                    hr,
                    f"`{name.removesuffix('.jsonl')}`",
                    group(len(jobs)),
                    group(len(recs)),
                    f"{span:.2f}",
                    f"{statistics.mean(loads):.1f}",
                    f"{max(loads):.1f}",
                    gib(max(j["peak_pss"] for j in jobs)),
                ]
            )
    out += table(
        ["Host run", "Batch", "Jobs", "Records", "Span h", "`load1` mean", "`load1` max", "Peak PSS GiB"],
        rows,
        ["l", "l", "r", "r", "r", "r", "r", "r"],
    )
    out += [
        "",
        "Sum of the batch spans: " + ", ".join(f"`{hr}` {totals[hr]:.1f} h" for hr in HOST_RUNS) + ".",
        "",
    ]
    return out


def parse_ts(ts: str) -> datetime.datetime:
    return datetime.datetime.strptime(ts, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC)


# -- section: measurements ---------------------------------------------------------------------------------------


def rows_cfg(sizes: list[str], widths: list[int]) -> list[tuple[str, str, int, int]]:
    return [(hr, s, r, w) for hr in HOST_RUNS for s in sizes for r in RATIOS for w in widths]


def measure_table(
    res: Results,
    sizes: list[str],
    widths: list[int],
    cols: list[tuple[str, Callable[[str, str, int, int], list[float]], Callable[[float], str]]],
) -> list[str]:
    """One row per host run, size, ratio and width; one column per (header, values, format)."""
    rows = []
    for hr, s, r, w in rows_cfg(sizes, widths):
        rows.append([hr, s, str(r), str(w)] + [med_spread(fn(hr, s, r, w), fmt) for _, fn, fmt in cols])
    return table(
        ["Host run", "Size", "Ratio", "Width"] + [h for h, _, _ in cols],
        rows,
        ["l", "l", "r", "r"] + ["r"] * len(cols),
    )


def col(
    res: Results, m: str, var: str, lib: str, metric: str, series: Series = NO_SERIES, width: int | None = None
) -> Callable[[str, str, int, int], list[float]]:
    """Values of one cell; ``width`` fixes the shard width (M5 and M6 run at width 3 only)."""

    def fn(hr: str, s: str, r: int, w: int) -> list[float]:
        return res.v(hr, m, var, lib, s, r, width or w, metric, series)

    return fn


def section_measurements(res: Results) -> list[str]:
    out = [
        "## 3. Measurements",
        "",
        (
            "Every cell shows the median over the runs and, in brackets, the minimum and maximum (5 runs, 3 at s12m; "
            "README 9). Times: s = seconds, ms = milliseconds; latencies are the per-run percentiles of the "
            "operations of one run (README 12.2), then the median over the runs. GiB = 2^30 bytes, MiB = 2^20 bytes. "
            "Variants (README 12.3): `st` single-threaded, `par` parallel with `P` workers, workstation GC, `par-sgc` "
            "parallel, server GC; `P` = "
            + ", ".join(f"{'/'.join(sorted(res.params[f'{hr} threads par'], key=int))} (`{hr}`)" for hr in HOST_RUNS)
            + "."
        ),
        "",
        "### 3.1 M1 load: `t1` (s), cache cold and warm",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [
            (f"`{v}` {c}", col(res, "M1", v, "none", "t1", cache(c)), sec)
            for c in ["cold", "warm"]
            for v in LOAD_VARIANTS
        ],
    )
    out += [
        "",
        "### 3.2 M1 phases at s1m and s12m (s), cache warm: `parse_phase` / `index_phase`",
        "",
    ]
    out += measure_table(
        res,
        BIG,
        WIDTHS,
        [
            (f"`{v}` {ph}", col(res, "M1", v, "none", f"{ph}_phase", cache("warm")), sec)
            for v in LOAD_VARIANTS
            for ph in ["parse", "index"]
        ],
    )
    out += [
        "",
        "### 3.3 M2 memory after load (GiB): `rss` and `managed_heap`",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [(f"`{v}` {mt}", col(res, "M2", v, "none", mt, cache("warm")), gib) for mt in ["rss"] for v in LOAD_VARIANTS]
        + [(f"`{v}` heap", col(res, "M2", v, "none", "managed_heap", cache("warm")), gib) for v in LOAD_VARIANTS],
    )
    out += [
        "",
        "### 3.4 M1b load with schema validation: `t1` (s), cache warm",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [(f"`{v}` `{lib}`", col(res, "M1b", v, lib, "t1", cache("warm")), sec) for lib in LIBS for v in LOAD_VARIANTS],
    )
    out += [
        "",
        "### 3.5 M1b at s12m: `validate_sum`, `convert_sum` and `schema_prepare` (s)",
        "",
        (
            "`validate_sum` is the sum over shards of the validation time (including the conversion), so in `par` and "
            "`par-sgc` it adds up the time of all workers; `convert_sum` is the conversion alone (optional metric)."
        ),
        "",
    ]
    out += measure_table(
        res,
        ["s12m"],
        WIDTHS,
        [
            (f"`{v}` `{lib}` {short}", col(res, "M1b", v, lib, mt, cache("warm")), sec)
            for lib in LIBS
            for v in LOAD_VARIANTS
            for mt, short in [("validate_sum", "validate")]
        ]
        + [(f"`st` `{lib}` convert", col(res, "M1b", "st", lib, "convert_sum", cache("warm")), sec) for lib in LIBS]
        + [(f"`st` `{lib}` prepare", col(res, "M1b", "st", lib, "schema_prepare", cache("warm")), sec) for lib in LIBS],
    )
    out += [
        "",
        "### 3.6 M3 single write, `write_p99` (ms), `st`",
        "",
    ]
    out += measure_table(
        res,
        BIG,
        WIDTHS,
        [
            (f"{'fsync' if f else 'no fsync'} {k}", col(res, "M3", "st", "none", "write_p99", kind_s(k, f)), lat)
            for f in [False, True]
            for k in ["node", "edge"]
        ],
    )
    out += [
        "",
        "### 3.7 M4 change detection: part (s) `st` (ms) and part (h) `par` (ms)",
        "",
        "`hash_bytes` is the same in every run and both cache states; it is shown in MiB.",
        "",
    ]
    out += measure_table(
        res,
        BIG,
        WIDTHS,
        [
            ("`shard_files`", col(res, "M4", "st", "none", "shard_files"), lambda v: group(round(v))),
            ("`stat_sweep_p50`", col(res, "M4", "st", "none", "stat_sweep_p50"), lat),
            ("`stat_sweep_p99`", col(res, "M4", "st", "none", "stat_sweep_p99"), lat),
            ("`hash_one_p50`", col(res, "M4", "st", "none", "hash_one_p50"), lat),
            ("`hash_sweep` cold", col(res, "M4", "par", "none", "hash_sweep", cache("cold")), lat),
            ("`hash_sweep` warm", col(res, "M4", "par", "none", "hash_sweep", cache("warm")), lat),
            ("`hash_bytes` MiB", col(res, "M4", "par", "none", "hash_bytes", cache("warm")), mib),
        ],
    )
    out += [
        "",
        "### 3.8 M4b reload one shard and M4c watcher latency (ms), `st`",
        "",
        "M4c (`fsw`) runs at s1m and s12m only (README 13).",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [
            ("M4b `reload_p50`", col(res, "M4b", "st", "none", "reload_p50"), lat),
            ("M4b `reload_p99`", col(res, "M4b", "st", "none", "reload_p99"), lat),
            ("M4c `notify_p50`", col(res, "M4c", "st", "fsw", "notify_p50"), lat),
            ("M4c `notify_p99`", col(res, "M4c", "st", "fsw", "notify_p99"), lat),
            ("M4c `notify_reload_p50`", col(res, "M4c", "st", "fsw", "notify_reload_p50"), lat),
            ("M4c `notify_reload_p99`", col(res, "M4c", "st", "fsw", "notify_reload_p99"), lat),
        ],
    )
    out += [
        "",
        "### 3.9 M5 traversal in memory, `query_p50` / `query_p99` (ms), `st`, width 3",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        [3],
        [
            (f"{q} {p}", col(res, "M5", "st", "none", f"query_{p}", query_s(q), 3), lat)
            for q in QUERIES
            for p in ["p50", "p99"]
        ],
    )
    out += [
        "",
        "### 3.10 M6 SQLite built from the store, width 3: build (s), memory increase and file size (MiB)",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        [3],
        [(f"`{v}` build", col(res, "M6", v, "none", "build", width=3), sec) for v in SQLITE]
        + [(f"`{v}` `rss_delta`", col(res, "M6", v, "none", "rss_delta", width=3), mib) for v in SQLITE]
        + [("`sqlite-file` `file_size`", col(res, "M6", "sqlite-file", "none", "file_size", width=3), mib)],
    )
    out += [
        "",
        "### 3.11 M6 SQL queries, `query_p99` (ms), width 3",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        [3],
        [(f"`{v}` {q}", col(res, "M6", v, "none", "query_p99", query_s(q), 3), lat) for v in SQLITE for q in QUERIES],
    )
    out += [
        "",
        "### 3.12 M6d SQLite-only model: `t1` (s), `rss` (GiB, warm) and `file_size` (MiB, warm)",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [(f"`{v}` {c}", col(res, "M6d", v, "none", "t1", cache(c)), sec) for v in SQLITE for c in ["cold", "warm"]]
        + [(f"`{v}` `rss`", col(res, "M6d", v, "none", "rss", cache("warm")), gib) for v in SQLITE]
        + [("`sqlite-file` `file_size`", col(res, "M6d", "sqlite-file", "none", "file_size", cache("warm")), mib)],
    )
    out += [
        "",
        "### 3.13 M6w SQLite write path, p99 (ms) per `kind`",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [
            (f"`{v}` {k} {step}", col(res, "M6w", v, "none", f"{step}_p99", kind_s(k)), lat)
            for v in SQLITE
            for k in ["node", "edge"]
            for step in ["row_update", "total"]
        ],
    )
    out += [
        "",
        "### 3.14 M6c reopen a SQLite cache: `t1` (s), `sqlite-file`, per cache and changed shards",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [
            (f"{c} {n}", col(res, "M6c", "sqlite-file", "none", "t1", cache_changes(c, n)), sec)
            for c in ["cold", "warm"]
            for n in CHANGES
        ],
    )
    out += [
        "",
        "### 3.15 M6c-o objects from a SQLite cache: `t1` (s), `sqlite-file`, per cache and changed shards",
        "",
    ]
    out += measure_table(
        res,
        SIZES,
        WIDTHS,
        [
            (f"{c} {n}", col(res, "M6c-o", "sqlite-file", "none", "t1", cache_changes(c, n)), sec)
            for c in ["cold", "warm"]
            for n in CHANGES
        ],
    )
    out += [
        "",
        "### 3.16 M6c and M6c-o phases at s12m, cache cold, 10 changed shards (s)",
        "",
    ]
    out += measure_table(
        res,
        ["s12m"],
        WIDTHS,
        [
            (f"M6c `{ph}`", col(res, "M6c", "sqlite-file", "none", ph, cache_changes("cold", 10)), sec)
            for ph in ["open", "stat_sweep", "apply"]
        ]
        + [
            (f"M6c-o `{ph}`", col(res, "M6c-o", "sqlite-file", "none", ph, cache_changes("cold", 10)), sec)
            for ph in ["read_rows", "stat_sweep", "apply"]
        ],
    )
    out.append("")
    return out


# -- section: verdicts -------------------------------------------------------------------------------------------

Getter = Callable[[str, str, int, int], tuple[str, float | None]]


def combine(
    parts: list[tuple[str, float | None]], fn: Callable[[list[float]], float] = sum
) -> tuple[str, float | None]:
    """Combine verdict inputs: the first non-ok state wins, else ``fn`` over the values."""
    for state, value in parts:
        if state != "ok" or value is None:
            return state, None
    return "ok", fn([v for _, v in parts if v is not None])


class Verdicts:
    """Verdicts of README 14 per threshold, model, variant (or composite) and library."""

    def __init__(self, res: Results) -> None:
        self.res = res
        # (threshold, model, name, size, width label) -> verdict counts; columns in the order of section 4
        self.counts: dict[tuple[str, str, str, str, str], Counter[str]] = defaultdict(Counter)
        self.columns: list[tuple[str, str, str]] = []
        self.worst: dict[tuple[str, str, str, str], tuple[float, str]] = {}
        # (threshold, model, name, size) -> [(host run, ratio, width label, verdict, value)], for section 6
        self.cells: dict[tuple[str, str, str, str], list[tuple[str, int, str, str, float | None]]] = defaultdict(list)

    def judge(
        self, tid: str, model: str, name: str, size: str, wlabel: str, state: str, value: float | None
    ) -> tuple[str, str]:
        """(verdict, cell text); the cell shows the verdict, the value, the margin and value / limit."""
        limit = LIMITS[tid][size]
        fmt = {"T1": sec, "T2": gib}.get(tid, lat)
        if (tid, model, name) not in self.columns:
            self.columns.append((tid, model, name))
        key = (tid, model, name, size)
        if state != "ok" or value is None:
            self.counts[key + (wlabel,)][state] += 1
            return state, state
        verdict = "pass" if value <= limit else "fail"
        self.counts[key + (wlabel,)][verdict] += 1
        q = value / limit
        if key not in self.worst or q > self.worst[key][0]:
            self.worst[key] = (q, fmt(value))
        margin = limit - value
        sign = "+" if margin >= 0 else "-"
        return verdict, f"{verdict} {fmt(value)} ({sign}{fmt(abs(margin))}; {q:.2f})"

    def table(
        self,
        tid: str,
        cols: list[tuple[str, str, str, Getter]],
        widths: list[int] | None = None,
    ) -> list[str]:
        """Rows: host run, size, ratio, width; columns: (model, name, header, getter)."""
        rows = []
        for hr in HOST_RUNS:
            for s in BIG:
                for r in RATIOS:
                    for w in widths or WIDTHS:
                        cells = []
                        wlabel = "2, 3" if widths == [3] else str(w)
                        for model, name, _, get in cols:
                            state, value = get(hr, s, r, w)
                            verdict, text = self.judge(tid, model, name, s, wlabel, state, value)
                            self.cells[(tid, model, name, s)].append((hr, r, wlabel, verdict, value))
                            cells.append(text)
                        rows.append([hr, s, str(r), wlabel + (" (3 measured)" if widths == [3] else "")] + cells)
        return table(
            ["Host run", "Size", "Ratio", "Width"] + [h for _, _, h, _ in cols],
            rows,
            ["l", "l", "r", "l"] + ["l"] * len(cols),
        )


def section_verdicts(res: Results) -> tuple[list[str], Verdicts]:
    vd = Verdicts(res)
    out = [
        "## 4. Threshold verdicts T1 to T6",
        "",
        (
            "README 14, s1m and s12m only. Value = median over the runs of the cell; sums are sums of medians. Each "
            "cell: verdict, value, (margin = limit minus value; value / limit). Verdict words: pass, fail, stopped, "
            "skipped, not measured. D2 models: (a) objects only, (b) hybrid (objects plus SQLite index), (c) SQLite "
            "only. **The hybrid values (b) are sums of separately measured parts and are an approximation.** "
            "Composite names `<load variant>+<sqlite variant>` appear only in this report (README 12.3). M5 and M6 run "
            "at width 3 only; their value stands for both widths (README 10, 14)."
        ),
        "",
        "Limits: "
        + "; ".join(
            f"{t} s1m {f(LIMITS[t]['s1m'])}, s12m {f(LIMITS[t]['s12m'])} {u}"
            for t, f, u in [
                ("T1", sec, "s"),
                ("T2", gib, "GiB"),
                ("T3", lat, "ms"),
                ("T4", lat, "ms"),
                ("T5", lat, "ms"),
                ("T6", lat, "ms"),
            ]
        )
        + ".",
        "",
    ]

    def m1(v: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M1", v, "none", s, r, w, "t1", cache("cold"))

    def m6build(sv: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M6", sv, "none", s, r, 3, "build")

    def m6d(sv: str, metric: str, c: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M6d", sv, "none", s, r, w, metric, cache(c))

    def m6c(m: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, m, "sqlite-file", "none", s, r, w, "t1", cache_changes("cold", 10))

    def m1b(v: str, lib: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M1b", v, lib, s, r, w, "t1", cache("warm"))

    def m2(v: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M2", v, "none", s, r, w, "rss", cache("warm"))

    def m6rss(sv: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, "M6", sv, "none", s, r, 3, "rss_delta")

    def plus(a: Getter, b: Getter) -> Getter:
        return lambda hr, s, r, w: combine([a(hr, s, r, w), b(hr, s, r, w)])

    composites = [(v, sv) for v in LOAD_VARIANTS for sv in SQLITE]
    out += ["### 4.1 T1 cold start until queries work: (a) objects and (c) SQLite only", ""]
    out += vd.table(
        "T1",
        [("(a)", v, f"(a) `{v}`", m1(v)) for v in LOAD_VARIANTS]
        + [("(c)", sv, f"(c) `{sv}`", m6d(sv, "t1", "cold")) for sv in SQLITE],
    )
    out += [
        "",
        "### 4.2 T1 (b) hybrid: M1 `t1` cold + M6 `build` (approximation)",
        "",
    ]
    out += vd.table("T1", [("(b)", f"{v}+{sv}", f"(b) `{v}+{sv}`", plus(m1(v), m6build(sv))) for v, sv in composites])
    out += [
        "",
        "### 4.3 T1 cache options: M6c (SQLite models) and M6c-o (objects), cache cold, 10 changed shards",
        "",
    ]
    out += vd.table(
        "T1",
        [
            ("cache options", "M6c sqlite-file", "M6c `sqlite-file`", m6c("M6c")),
            ("cache options", "M6c-o sqlite-file", "M6c-o `sqlite-file`", m6c("M6c-o")),
        ],
    )
    out += [
        "",
        "### 4.4 T1 including validation (information): M1b `t1`, cache warm, per library",
        "",
    ]
    out += vd.table(
        "T1",
        [("information (M1b)", f"{v} {lib}", f"`{v}` `{lib}`", m1b(v, lib)) for lib in LIBS for v in LOAD_VARIANTS],
    )
    out += [
        "",
        "### 4.5 T2 memory after load: (a) M2 `rss` and (c) M6d `rss` (warm)",
        "",
    ]
    out += vd.table(
        "T2",
        [("(a)", v, f"(a) `{v}`", m2(v)) for v in LOAD_VARIANTS]
        + [("(c)", sv, f"(c) `{sv}`", m6d(sv, "rss", "warm")) for sv in SQLITE],
    )
    out += [
        "",
        "### 4.6 T2 (b) hybrid: M2 `rss` + M6 `rss_delta` (approximation)",
        "",
    ]
    out += vd.table("T2", [("(b)", f"{v}+{sv}", f"(b) `{v}+{sv}`", plus(m2(v), m6rss(sv))) for v, sv in composites])

    def t3a(hr: str, s: str, r: int, w: int) -> tuple[str, float | None]:
        return combine(
            [res.state(hr, "M3", "st", "none", s, r, w, "write_p99", kind_s(k, False)) for k in ["node", "edge"]], max
        )

    def t3b(sv: str) -> Getter:
        def get(hr: str, s: str, r: int, w: int) -> tuple[str, float | None]:
            per_kind = [
                combine(
                    [
                        res.state(hr, "M3", "st", "none", s, r, w, "write_p99", kind_s(k, False)),
                        res.state(hr, "M6w", sv, "none", s, r, w, "row_update_p99", kind_s(k)),
                    ]
                )
                for k in ["node", "edge"]
            ]
            return combine(per_kind, max)

        return get

    def t3c(sv: str) -> Getter:
        return lambda hr, s, r, w: combine(
            [res.state(hr, "M6w", sv, "none", s, r, w, "total_p99", kind_s(k)) for k in ["node", "edge"]], max
        )

    out += [
        "",
        "### 4.7 T3 single write, p99, without fsync (max over `kind`)",
        "",
        "(a) M3 `write_p99`; (b) M3 `write_p99` + M6w `row_update_p99` per `kind` (approximation); (c) M6w `total_p99`.",
        "",
    ]
    out += vd.table(
        "T3",
        [("(a)", "st", "(a) `st`", t3a)]
        + [("(b)", f"st+{sv}", f"(b) `st+{sv}`", t3b(sv)) for sv in SQLITE]
        + [("(c)", sv, f"(c) `{sv}`", t3c(sv)) for sv in SQLITE],
    )

    def q99(m: str, v: str, q: str) -> Getter:
        return lambda hr, s, r, w: res.state(hr, m, v, "none", s, r, 3, "query_p99", query_s(q))

    def qmin(sv: str, q: str) -> Getter:
        return lambda hr, s, r, w: combine([q99("M5", "st", q)(hr, s, r, w), q99("M6", sv, q)(hr, s, r, w)], min)

    for tid, q, title in [("T4", "neighbours", "neighbour query"), ("T5", "hop2", "2-hop query")]:
        out += [
            "",
            f"### 4.{8 if tid == 'T4' else 9} {tid} {title}, p99 (`query` {q})",
            "",
            "(a) M5; (b) the faster of M5 and M6 (approximation); (c) M6.",
            "",
        ]
        out += vd.table(
            tid,
            [("(a)", "st", "(a) `st`", q99("M5", "st", q))]
            + [("(b)", f"st+{sv}", f"(b) `st+{sv}`", qmin(sv, q)) for sv in SQLITE]
            + [("(c)", sv, f"(c) `{sv}`", q99("M6", sv, q)) for sv in SQLITE],
            widths=[3],
        )
    out += [
        "",
        "### 4.10 T6 change check before a read: M4 part (s) `stat_sweep_p99`, `st` (all D2 models)",
        "",
    ]
    out += vd.table(
        "T6",
        [("all", "st", "`st`", lambda hr, s, r, w: res.state(hr, "M4", "st", "none", s, r, w, "stat_sweep_p99"))],
    )
    out.append("")
    return out, vd


def counts_text(c: Counter[str]) -> str:
    """Verdict counts, pass first."""
    order = ["pass", "fail", "stopped", "skipped"]
    return (
        ", ".join(f"{k} {group(c[k])}" for k in sorted(c, key=lambda k: (order.index(k) if k in order else 9, k)))
        or "-"
    )


def section_verdict_summary(vd: Verdicts) -> list[str]:
    out = [
        "## 5. Verdict summary",
        "",
        (
            f"Counts over the cells of section 4 per size and shard width ({len(HOST_RUNS)} host runs × 3 ratios = "
            f"{3 * len(HOST_RUNS)} cells each; T4 "
            "and T5 have one row for both widths, because width 3 stands for both). Worst = the highest value / limit "
            "of the column and size, with its value (T1 s, T2 GiB, T3 to T6 ms)."
        ),
        "",
    ]
    rows = []
    for tid, model, name in vd.columns:
        cells = [tid, model, f"`{name}`"]
        for s in BIG:
            for wl in ["2", "3"] if tid not in ("T4", "T5") else ["2, 3"]:
                cells.append(counts_text(vd.counts[(tid, model, name, s, wl)]))
            if tid in ("T4", "T5"):
                cells.append("as width 2")
            w = vd.worst.get((tid, model, name, s))
            cells.append(f"{w[0]:.2f} ({w[1]})" if w else "-")
        rows.append(cells)
    out += table(
        [
            "Threshold",
            "Model",
            "Variant",
            "s1m width 2",
            "s1m width 3",
            "s1m worst",
            "s12m width 2",
            "s12m width 3",
            "s12m worst",
        ],
        rows,
        ["l", "l", "l", "l", "l", "r", "l", "l", "r"],
    )
    total: Counter[str] = Counter()
    info: Counter[str] = Counter()
    for (_, model, _, _, _), c in vd.counts.items():
        (info if model.startswith("information") else total).update(c)
    out += [
        "",
        "All judged verdicts (without the M1b information rows): "
        + counts_text(total)
        + "; M1b information rows: "
        + counts_text(info)
        + ".",
        "",
    ]
    return out


def headline_table(vd: Verdicts) -> list[str]:
    """Verdict counts per threshold and model (all variants, host runs, ratios and widths)."""
    per: dict[tuple[str, str], dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    names: dict[tuple[str, str], list[str]] = defaultdict(list)
    for tid, model, name in vd.columns:
        names[(tid, model)].append(f"`{name}`")
        for s in BIG:
            for wl in ["2", "3", "2, 3"]:
                per[(tid, model)][s].update(vd.counts.get((tid, model, name, s, wl), Counter()))
    rows = [
        [
            tid,
            model + (" hybrid (approximation)" if model == "(b)" else ""),
            ", ".join(names[(tid, model)]),
            counts_text(per[(tid, model)]["s1m"]),
            counts_text(per[(tid, model)]["s12m"]),
        ]
        for tid, model in sorted(
            dict.fromkeys((t, m) for t, m, _ in vd.columns), key=lambda k: (k[0], MODELS.index(k[1]))
        )
    ]
    return table(["Threshold", "Model", "Variants", "s1m", "s12m"], rows, ["l", "l", "l", "l", "l"])


# -- section: findings -------------------------------------------------------------------------------------------


def job_hours(res: Results) -> dict[tuple[str, str, str], float]:
    """Job time per host run, batch label and size: the time from the last record of the previous job (or the
    batch start) to the last record of the job, so warm-up jobs count to the next measured job of the same cell."""
    out: dict[tuple[str, str, str], float] = defaultdict(float)
    for hr in HOST_RUNS:
        for name in res.files[hr]:
            jobs = sorted(
                (j for j in res.jobs.values() if j["hr"] == hr and j["batch"] == name), key=lambda j: j["last"]
            )
            prev = datetime.datetime.strptime(name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
            label = name.removesuffix(".jsonl")[17:]
            for j in jobs:
                end = parse_ts(j["last"])
                out[(hr, label, j["size"])] += (end - prev).total_seconds() / 3600
                prev = end
    return out


Cell = tuple[str, int, str, str, float | None]  # host run, ratio, width label, verdict, value


def cell_label(c: Cell, fmt: Callable[[float], str] | None = None, unit: str = "") -> str:
    """`host run` r<ratio>-c<width> and, with ``fmt``, the value (T4 and T5 cells stand for both widths)."""
    hr, r, wl, _, value = c
    text = f"`{hr}` r{r}" + ("" if wl == "2, 3" else f"-c{wl}")
    if fmt is not None and value is not None:
        text += f" {fmt(value)}{unit}"
    return text


def describe(cells: list[Cell], fmt: Callable[[float], str], unit: str) -> str:
    """Fail count of a verdict column and size; the smaller group (fails or passes) is named with its values."""
    n = len(cells)
    bad = [c for c in cells if c[3] == "fail"]
    good = [c for c in cells if c[3] == "pass"]
    rest = n - len(bad) - len(good)
    if not bad:
        text = f"passes in all {n} cells" if not rest else f"passes in {len(good)} of {n} cells"
    elif not good:
        text = f"fails in all {n} cells" if not rest else f"fails in {len(bad)} of {n} cells"
    else:
        widths = sorted({c[2] for c in cells})
        split = ""
        if len(widths) > 1:
            split = (
                ", ".join(
                    f"width {w}: {sum(c[2] == w for c in bad)} of {sum(c[2] == w for c in cells)}" for w in widths
                )
                + "; "
            )
        few, verb = (bad, "fails") if len(bad) <= len(good) else (good, "passes")
        text = (
            f"fails in {len(bad)} of {n} cells ({split}{verb} in "
            + ", ".join(cell_label(c, fmt, unit) for c in few)
            + ")"
        )
    if rest:
        text += f", {rest} not judged"
    return text


def fails(vd: Verdicts, tid: str, model: str, name: str, size: str) -> list[Cell]:
    return [c for c in vd.cells[(tid, model, name, size)] if c[3] == "fail"]


def hosts_of(cells: list[Cell]) -> list[str]:
    """The host runs of the cells, in report order."""
    return [hr for hr in HOST_RUNS if any(c[0] == hr for c in cells)]


def code_list(names: list[str]) -> str:
    """`a`, `b` and `c`."""
    quoted = [f"`{n}`" for n in names]
    if len(quoted) < 2:
        return "".join(quoted) or "none"
    return ", ".join(quoted[:-1]) + " and " + quoted[-1]


def vname(name: str) -> str:
    """A verdict column name as code words: `st` `jsonschema-net`."""
    return " ".join(f"`{p}`" for p in name.split(" "))


def rng(values: Iterable[float], fmt: Callable[[float], str] = lambda v: f"{v:.2f}") -> str:
    """'a to b' over the values (one value alone); ``n/a`` without a value (a host run with partial data)."""
    values = list(values)
    if not values:
        return "n/a"
    lo, hi = fmt(min(values)), fmt(max(values))
    return lo if lo == hi else f"{lo} to {hi}"


def local(ts: datetime.datetime) -> str:
    """A UTC time as local time of the hosts (CET, UTC+1, all runs were in December)."""
    return ts.astimezone(CET).strftime("%Y-%m-%d %H:%M")


def run_span(res: Results, hr: str) -> str:
    jobs = [j for j in res.jobs.values() if j["hr"] == hr]
    start = datetime.datetime.strptime(min(res.files[hr])[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
    last = max(parse_ts(j["last"]) for j in jobs)
    return f"{local(start)} to {local(last)}"


def section_findings(res: Results, vd: Verdicts, envs: dict[str, dict[str, Any]]) -> list[str]:
    out = [
        "## 6. Findings and anomalies",
        "",
        (
            "Every number in this section is computed from the records (medians over the runs of a cell, as in "
            "sections 3 to 5), unless the text names another source (the plan or the job logs). Statements about "
            "causes are labelled as inferred or as a hypothesis; they were not measured."
        ),
        "",
    ]
    st_ok = all(sum(res.status[hr].values()) == res.status[hr]["ok"] for hr in HOST_RUNS)
    out += [
        "### 6.1 No stopped, failed or skipped records",
        "",
        (
            f"{'Every' if st_ok else 'Not every'} record has status `ok`: "
            + ", ".join(
                f"`{hr}` {group(res.status[hr]['ok'])} of {group(sum(res.status[hr].values()))}" for hr in HOST_RUNS
            )
            + (
                ". No job hit the memory limit, the system memory watchdog or the 30-minute cap, so no s12m run was "
                "skipped, and no correctness or fixture check failed (REQ-009, ACC-003, ACC-006)."
                if st_ok
                else "; the other records are listed in section 1."
            )
        ),
        "",
    ]

    # 6.2 s12m scaling
    ent = {
        s: res.med(HOST_RUNS[0], "M1", "st", "none", s, 5, 3, "entities", cache("warm")) for s in SIZES
    }  # the same on every host
    efac = (ent["s12m"] or 0) / (ent["s1m"] or 1)
    hours = job_hours(res)
    out += [
        "### 6.2 SQLite models and s12m scaling against the projection",
        "",
        (
            f"s12m has {efac:.1f} times the entities of s1m ({group(round(ent['s1m'] or 0))} and "
            f"{group(round(ent['s12m'] or 0))} at ratio 5). The run projection of quick summary (a) scaled s12m "
            "linearly with the entity count. The table gives the s12m / s1m factor of the medians at ratio 5, width "
            "3 (M6 and M5 at width 3 anyway); a factor above the entity factor is super-linear."
        ),
        "",
    ]
    probes = [
        ("M1 `st` cold `t1`", "M1", "st", "t1", cache("cold")),
        ("M1 `par` warm `t1`", "M1", "par", "t1", cache("warm")),
        ("M6 `sqlite-mem` `build`", "M6", "sqlite-mem", "build", NO_SERIES),
        ("M6 `sqlite-file` `build`", "M6", "sqlite-file", "build", NO_SERIES),
        ("M6d `sqlite-mem` cold `t1`", "M6d", "sqlite-mem", "t1", cache("cold")),
        ("M6d `sqlite-file` cold `t1`", "M6d", "sqlite-file", "t1", cache("cold")),
        ("M6w `sqlite-file` node `total_p50`", "M6w", "sqlite-file", "total_p50", kind_s("node")),
        ("M6c cold 10 `t1`", "M6c", "sqlite-file", "t1", cache_changes("cold", 10)),
        ("M6c-o cold 10 `t1`", "M6c-o", "sqlite-file", "t1", cache_changes("cold", 10)),
        ("M6 `sqlite-file` hop2 `query_p99`", "M6", "sqlite-file", "query_p99", query_s("hop2")),
    ]
    rows = []
    scale: dict[str, dict[str, float]] = {}
    for label, m, v, metric, ser in probes:
        cells = [label]
        scale[label] = {}
        for hr in HOST_RUNS:
            a = res.med(hr, m, v, "none", "s12m", 5, 3, metric, ser)
            b = res.med(hr, m, v, "none", "s1m", 5, 3, metric, ser)
            cells.append(factor(a, b))
            if a is not None and b:
                scale[label][hr] = a / b
        rows.append(cells)
    out += table(["Median s12m / s1m (ratio 5, width 3)"] + [f"`{hr}`" for hr in HOST_RUNS], rows)
    rows = []
    share: dict[str, float] = {}
    sqlite_h: dict[str, float] = {}
    for hr in HOST_RUNS:
        tot = sum(h for (h2, lb, _), h in hours.items() if h2 == hr and lb == "cs-sqlite")
        big = hours.get((hr, "cs-sqlite", "s12m"), 0.0)
        sqlite_h[hr] = tot
        if tot:
            share[hr] = big / tot
        rows.append([hr, f"{tot:.2f}", f"{big:.2f}", f"{big / tot:.2f}" if tot else "-"])
    out += [
        "",
        (
            "Time of the `cs-sqlite` batch (M6d, M6w, M6c, M6c-o; job time from the record timestamps, warm-ups "
            "included) and its s12m part:"
        ),
        "",
    ]
    out += table(["Host run", "`cs-sqlite` h", "s12m h", "s12m share"], rows)

    def vals(label: str, hrs: list[str] | None = None) -> list[float]:
        return [f for hr, f in scale[label].items() if hrs is None or hr in hrs]

    def growth(values: list[float]) -> str:
        if min(values) > efac:
            return "faster than the entity count"
        if max(values) <= efac:
            return "at most linearly"
        return "about linearly"

    vms = vm_hosts(envs)
    vm_runs = runs_on(vms)
    not_vm = [hr for hr in HOST_RUNS if hr not in vm_runs]
    build = vals("M6 `sqlite-mem` `build`") + vals("M6 `sqlite-file` `build`")
    m6d_cold = vals("M6d `sqlite-mem` cold `t1`", not_vm) + vals("M6d `sqlite-file` cold `t1`", not_vm)
    m6d_vm = vals("M6d `sqlite-mem` cold `t1`", vm_runs) + vals("M6d `sqlite-file` cold `t1`", vm_runs)
    m6d_text = f"{rng(m6d_cold)} times outside {words(vms)}, {rng(m6d_vm)} on {words(vms)}" if vms else rng(m6d_cold)
    m6c = vals("M6c cold 10 `t1`")
    m6co = vals("M6c-o cold 10 `t1`")
    hop2 = vals("M6 `sqlite-file` hop2 `query_p99`")
    proj = {hr: sqlite_h[hr] / p for hr, p in SQLITE_PROJECTION_H.items() if sqlite_h.get(hr)}
    by_src: dict[str, list[str]] = defaultdict(list)
    for hr, p in SQLITE_PROJECTION_H.items():
        if hr in HOST_RUNS:
            by_src[SQLITE_PROJECTION_SRC[hr]].append(f"`{hr}` {p:.2f} h")
    out += [
        "",
        (
            "Against the projection of quick summary (a) ("
            + "; ".join(f"{src}: {', '.join(parts)}" for src, parts in by_src.items())
            + "; not in the records), `cs-sqlite` took "
            + ", ".join(f"`{hr}` {f:.2f}" for hr, f in proj.items())
            + " times the projected time on the hosts that had a projection, and s12m holds "
            + rng(list(share.values()), lambda v: f"{100 * v:.0f}")
            + f" % of the batch on every host run. Building a SQLite database grows {growth(build)} (M6 `build` "
            f"{rng(build)} times, M6d cold `t1` {m6d_text}), and "
            "every M6d and M6w job builds one (M6w in its untimed setup), as does every `prep-cache` job. The M6c "
            f"reopen ({rng(m6c)} times) grows {growth(m6c)}, M6c-o ({rng(m6co)} times) {growth(m6co)}; the SQL "
            f"2-hop query grows {growth(hop2)} ({rng(hop2)} times)."
            + (
                f" On {words(vms)}, the factors of the cold loads are low because its s1m cold loads are already slow "
                "(section 6.4)."
                if vms
                else ""
            )
        ),
        "",
    ]

    # 6.3 M1b par njsonschema
    out += [
        "### 6.3 M1b `par` with NJsonSchema under workstation GC on many-core hosts",
        "",
        (
            "M1b `t1` (s, median) at s12m, ratio 10, width 3, per variant and library. `par` uses workstation GC with "
            "`P` workers; `par-sgc` uses server GC with the same workers."
        ),
        "",
    ]
    rows = []
    par_fac: dict[str, list[float]] = defaultdict(list)
    slower_than_st = []
    for hr in HOST_RUNS:
        cells = [hr]
        for lib in LIBS:
            m1b = {v: res.med(hr, "M1b", v, lib, "s12m", 10, 3, "t1", cache("warm")) for v in LOAD_VARIANTS}
            cells += [sec(m1b[v]) if m1b[v] is not None else "-" for v in LOAD_VARIANTS]
            cells.append(factor(m1b["par"], m1b["par-sgc"]))
            if m1b["par"] is not None and m1b["par-sgc"]:
                par_fac[hr].append(m1b["par"] / m1b["par-sgc"])
            if lib == "njsonschema" and m1b["par"] is not None and m1b["st"] is not None and m1b["par"] > m1b["st"]:
                slower_than_st.append(hr)
        rows.append(cells)
    out += table(
        ["Host run"]
        + [h for lib in LIBS for h in [f"`st` `{lib}`", f"`par` `{lib}`", f"`par-sgc` `{lib}`", "`par` / `par-sgc`"]],
        rows,
    )
    workers = {hr: "/".join(sorted(res.params[f"{hr} threads par"])) for hr in HOST_RUNS}
    m1b_t1 = [(v, k) for k, vs in res.vals.items() if k[1] == "M1b" and k[7] == "t1" for v in vs]
    longest, lk = max(m1b_t1)
    top_med = max(
        (statistics.median(vs), k) for k, vs in res.vals.items() if k[1] == "M1b" and k[7] == "t1" and len(vs) > 0
    )

    def m1b_cell(k: tuple[Any, ...]) -> str:
        return f"`{k[0]}` `{k[2]}` `{k[3]}` {k[4]}-r{k[5]}-c{k[6]}"

    info = [name for tid, model, name in vd.columns if tid == "T1" and model == "information (M1b)"]
    clean = [n for n in info if not any(fails(vd, "T1", "information (M1b)", n, s) for s in BIG)]
    dirty = [n for n in info if n not in clean]
    per_size = len(vd.cells[("T1", "information (M1b)", info[0], "s1m")]) if info else 0
    out += [
        "",
        (
            "`par` / `par-sgc` per host run (both libraries): "
            + ", ".join(f"`{hr}` ({workers[hr]} workers) {rng(par_fac[hr])}" for hr in HOST_RUNS if par_fac[hr])
            + ". With `njsonschema`, `par` is slower than `st` on "
            + code_list(slower_than_st)
            + ". Inferred, not measured: with workstation GC all workers allocate from one GC heap and wait for its "
            "collections; NJsonSchema parses every line a second time into a Newtonsoft `JToken` tree, so it "
            f"allocates more per entity and suffers most. The longest M1b job took {sec(longest)} s of `t1` "
            f"({m1b_cell(lk)}); the highest median is {sec(top_med[0])} s ({m1b_cell(top_med[1])}); both are far "
            "below the 30-minute cap."
        ),
        "",
        (
            f"T1 including validation (sections 4.4 and 5; {per_size} cells per size: {len(HOST_RUNS)} host runs × 3 "
            "ratios × 2 "
            "widths) passes in every cell at s1m and s12m for "
            + (", ".join(vname(n) for n in clean) or "no variant and library")
            + ". "
            + " ".join(
                f"{vname(n)}: at s1m it {describe(vd.cells[('T1', 'information (M1b)', n, 's1m')], sec, ' s')}; "
                f"at s12m it {describe(vd.cells[('T1', 'information (M1b)', n, 's12m')], sec, ' s')}."
                for n in dirty
            )
        ),
        "",
    ]

    # 6.4 cold cache on the virtual machines
    out += [
        "### 6.4 Cold page cache" + (f" on {words(vms)}" if vms else ""),
        "",
        "Median cold / warm factor at ratio 5, width 3 (s1m and s12m):",
        "",
    ]
    cw = [
        ("M1 `st` `t1`", "M1", "st", "t1", cache("cold"), cache("warm")),
        ("M1 `par` `t1`", "M1", "par", "t1", cache("cold"), cache("warm")),
        ("M4 (h) `par` `hash_sweep`", "M4", "par", "hash_sweep", cache("cold"), cache("warm")),
        ("M6d `sqlite-file` `t1`", "M6d", "sqlite-file", "t1", cache("cold"), cache("warm")),
        ("M6c 10 `t1`", "M6c", "sqlite-file", "t1", cache_changes("cold", 10), cache_changes("warm", 10)),
        ("M6c-o 10 `t1`", "M6c-o", "sqlite-file", "t1", cache_changes("cold", 10), cache_changes("warm", 10)),
    ]
    rows = []
    cwf: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    for label, m, v, metric, c, w in cw:
        for s in BIG:
            row = [label, s]
            for hr in HOST_RUNS:
                a = res.med(hr, m, v, "none", s, 5, 3, metric, c)
                b = res.med(hr, m, v, "none", s, 5, 3, metric, w)
                row.append(factor(a, b))
                if a is not None and b:
                    cwf[(label, s)][hr] = a / b
            rows.append(row)
    out += table(["Measurement", "Size"] + [f"`{hr}`" for hr in HOST_RUNS], rows, ["l", "l"] + ["r"] * len(HOST_RUNS))
    m1c = {hr: res.med(hr, "M1", "st", "none", "s1m", 5, 3, "t1", cache("cold")) for hr in HOST_RUNS}

    def cw_vals(label: str, hrs: list[str]) -> list[float]:
        return [cwf[(label, s)][hr] for s in BIG for hr in hrs if hr in cwf[(label, s)]]

    longest_batch = {
        lb: max(HOST_RUNS, key=lambda hr: sum(h for (h2, l2, _), h in hours.items() if h2 == hr and l2 == lb))
        for lb in ["cs-m1", "cs-sqlite"]
    }
    cold_top = {}
    for tid, model, name in vd.columns:
        if tid == "T1" and model in ("(a)", "(c)"):
            for s in BIG:
                for c in vd.cells[(tid, model, name, s)]:
                    if c[4] is not None and (s not in cold_top or c[4] > (cold_top[s][4] or 0)):
                        cold_top[s] = c
    m6c_fails = [
        (s, c)
        for name in ["M6c sqlite-file", "M6c-o sqlite-file"]
        for s in BIG
        for c in fails(vd, "T1", "cache options", name, s)
    ]
    m6c_top = max(m6c_fails, key=lambda sc: sc[1][4] or 0) if m6c_fails else None
    out += [
        "",
        (
            "M1 `st` cold `t1` at s1m-r5-c3: "
            + ", ".join(f"`{hr}` {sec(m1c[hr])} s" for hr in HOST_RUNS if m1c[hr] is not None)
            + "".join(
                f". {h} is a {virt['systemd_detect_virt'].upper()} virtual machine (`results/env/{h}.json`: "
                f"{virt['sys_vendor']}, data directory on `{dd['source']}`, {dd['fstype']}); after the eviction of the "
                "guest page cache its reads go to the virtual disk"
                for h in vms
                for virt, dd in [(envs[h]["machine"]["virtualization"], envs[h]["machine"]["data_dir"])]
            )
            + (
                f". On {words(vms)} the cold / warm factor of the M4 (h) hash sweep is "
                f"{rng(cw_vals('M4 (h) `par` `hash_sweep`', vm_runs))} and that of M1 `st` "
                f"{rng(cw_vals('M1 `st` `t1`', vm_runs))} (other host runs: "
                f"{rng(cw_vals('M4 (h) `par` `hash_sweep`', not_vm))} and {rng(cw_vals('M1 `st` `t1`', not_vm))})"
                if vms
                else ""
            )
            + ". The longest `cs-m1` batch was on `"
            + longest_batch["cs-m1"]
            + "`, the longest `cs-sqlite` batch on `"
            + longest_batch["cs-sqlite"]
            + "` (section 6.2). The highest cold T1 value of section 4.1 is on "
            + " and ".join(f"`{cold_top[s][0]}` at {s} ({sec(cold_top[s][4] or 0)} s)" for s in BIG if s in cold_top)
            + ". T1 cache options (section 4.3, cache cold) fail only on "
            + code_list(hosts_of([c for _, c in m6c_fails]))
            + (f" (highest {sec(m6c_top[1][4] or 0)} s, {m6c_top[0]} {cell_label(m6c_top[1])})" if m6c_top else "")
            + ". The cause inside the virtual disk stack is not measured. The M6c s12m factors below 1 (on "
            + code_list([hr for hr, f in cwf[("M6c 10 `t1`", "s12m")].items() if f < 1])
            + ") are an anomaly of their own (section 6.9)."
        ),
        "",
    ]

    out += section_w8(res)

    # 6.6 memory peaks
    out += [
        "### 6.6 Memory peaks",
        "",
        (
            "Highest `params.peak_pss_bytes` (process tree PSS sampled by the launcher, GiB) per measurement and "
            "variant at s12m, and the lowest memory limit of those jobs (`params.limit_bytes`, README 9.7):"
        ),
        "",
    ]
    groups: dict[tuple[str, str], dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for j in res.jobs.values():
        if j["size"] == "s12m":
            groups[(j["measurement"], j["variant"] + (f" `{j['lib']}`" if j["lib"] != "none" else ""))][j["hr"]].append(
                j
            )
    rows = []
    for (m, v), per in sorted(groups.items()):
        rows.append(
            [m, f"`{v}`" if "`" not in v else f"`{v.split(' ')[0]}` {v.split(' ', 1)[1]}"]
            + [gib(max(j["peak_pss"] for j in per[hr])) if per.get(hr) else "-" for hr in HOST_RUNS]
            + [gib(min(j["limit"] for hr in HOST_RUNS for j in per.get(hr, [])))]
        )
    out += table(
        ["Measurement", "Variant"] + [f"`{hr}`" for hr in HOST_RUNS] + ["Lowest limit"],
        rows,
        ["l", "l"] + ["r"] * (len(HOST_RUNS) + 1),
    )
    top = max(res.jobs.values(), key=lambda j: j["peak_pss"])
    near = max(res.jobs.values(), key=lambda j: j["peak_pss"] / j["limit"])

    def peak(m: str, v: str, lib: str, hr: str) -> float | None:
        jobs = groups[(m, v + (f" `{lib}`" if lib != "none" else ""))].get(hr, [])
        return max(j["peak_pss"] for j in jobs) if jobs else None  # None: a host run with partial data

    sgc_ratio = {
        (m, lib, hr): f
        for m, libs in [("M1", ["none"]), ("M1b", LIBS)]
        for lib in libs
        for hr in HOST_RUNS
        if (f := ratio_of(peak(m, "par-sgc", lib, hr), peak(m, "par", lib, hr))) is not None
    }
    m1_max = max((f for (m, _, _), f in sgc_ratio.items() if m == "M1"), default=None)
    (_, b_lib, b_hr), b_max = max(
        ((k, f) for k, f in sgc_ratio.items() if k[0] == "M1b"), key=lambda kf: kf[1], default=(("", "", ""), None)
    )
    highest = max(groups.items(), key=lambda g: max(j["peak_pss"] for js in g[1].values() for j in js))[0]
    t2_fails = [c for (tid, _, _, _), cs in vd.cells.items() if tid == "T2" for c in cs if c[3] != "pass"]
    most_host = max(HOSTS, key=lambda h: envs[h]["machine"]["cpu"]["logical_cpus"])
    most_cpus = envs[most_host]["machine"]["cpu"]["logical_cpus"]
    out += [
        "",
        (
            f"The highest peak of all jobs: {gib(top['peak_pss'])} GiB ({top['measurement']} `{top['variant']}` "
            f"{top['size']}-r{top['ratio']}-c{top['chars']}, `{top['hr']}`), against a limit of {gib(top['limit'])} "
            f"GiB for that job. The highest peak / limit of any job is {near['peak_pss'] / near['limit']:.2f}, so no "
            "job came near a memory stop"
            + (", and T2 passes everywhere (section 4.5)" if not t2_fails else "")
            + f". The plan's risk that `par-sgc` (one server-GC heap per logical CPU, {most_cpus} on {most_host}) needs "
            "much more "
            "memory than `par` stayed small: the `par-sgc` / `par` factor of the s12m peaks is at most "
            f"{num_na(m1_max)} in M1 and at most {num_na(b_max)} in M1b"
            + (
                f" (`{b_hr}`, `{b_lib}`: {gib(peak('M1b', 'par-sgc', b_lib, b_hr) or 0)} against "
                f"{gib(peak('M1b', 'par', b_lib, b_hr) or 0)} GiB). "
                if b_max is not None
                else ". "
            )
            + f"{highest[0]} {vname(highest[1].replace('`', ''))} has the highest peaks"
            + ("; it holds the store and the in-memory database at once." if highest == ("M6", "sqlite-mem") else ".")
        ),
        "",
    ]
    out += section_writes(res, vd)

    # 6.8 queries
    def q_text(tid: str) -> str:
        parts = []
        for model, name in [("(a)", "st")] + [("(c)", sv) for sv in SQLITE]:
            label = "M5 (in memory, model (a))" if model == "(a)" else f"M6 {vname(name)} (model (c))"
            parts.append(
                f"{label} at s1m {describe(vd.cells[(tid, model, name, 's1m')], lat, ' ms')}, at s12m "
                f"{describe(vd.cells[(tid, model, name, 's12m')], lat, ' ms')}"
            )
        hyb = [c for sv in SQLITE for s in BIG for c in fails(vd, tid, "(b)", f"st+{sv}", s)]
        return "; ".join(parts) + (
            ". The hybrid (b), the faster of M5 and M6, "
            + ("passes in every cell" if not hyb else f"fails in {len(hyb)} cells")
            + "."
        )

    m5_m6 = [
        b / a
        for hr in HOST_RUNS
        for s in BIG
        for r in RATIOS
        for sv in SQLITE
        if (a := res.med(hr, "M5", "st", "none", s, r, 3, "query_p99", query_s("hop2")))
        and (b := res.med(hr, "M6", sv, "none", s, r, 3, "query_p99", query_s("hop2"))) is not None
    ]
    out += [
        "### 6.8 Queries: in memory against SQL",
        "",
        (
            f"One cell per host run and ratio (width 3 stands for both widths, {3 * len(HOST_RUNS)} cells per size). "
            "T4 (neighbours): " + q_text("T4")
        ),
        "",
        (
            "T5 (2-hop): "
            + q_text("T5")
            + f" The M6 2-hop p99 is {rng(m5_m6, lambda v: f'{v:.1f}')} times that of M5 over all cells. "
            "`sqlite-mem` and `sqlite-file` are close to each other (sections 3.9, 3.11, 4.8, 4.9)."
        ),
        "",
    ]
    out += section_cache_anomaly(res, vm_runs, vms)
    out += section_dgx2(res, vd, envs, 10)
    return out


def section_w8(res: Results) -> list[str]:
    """6.5: `nxt-w8` against `nxt` (same machine, fewer workers); only when both host runs are in the report."""
    if not {"nxt", "nxt-w8"} <= set(HOST_RUNS):
        return []
    p_nxt, p_w8 = ("/".join(sorted(res.params[f"{hr} threads par"])) for hr in ["nxt", "nxt-w8"])
    out = [
        "### 6.5 `nxt-w8` against `nxt`",
        "",
        (
            f"Factor `nxt-w8` / `nxt` of the medians (same machine, `P` {p_w8} against {p_nxt}; "
            "`DOTNET_PROCESSOR_COUNT=8`, `DOTNET_GCNoAffinitize=1`), ratio 5, width 3:"
        ),
        "",
    ]
    w8 = [
        ("M1 `st` warm `t1`", "M1", "st", "none", "t1", cache("warm")),
        ("M1 `par` warm `t1`", "M1", "par", "none", "t1", cache("warm")),
        ("M1 `par-sgc` warm `t1`", "M1", "par-sgc", "none", "t1", cache("warm")),
        ("M2 `par` `rss`", "M2", "par", "none", "rss", cache("warm")),
        ("M2 `par-sgc` `rss`", "M2", "par-sgc", "none", "rss", cache("warm")),
        ("M1b `par` `jsonschema-net` `t1`", "M1b", "par", "jsonschema-net", "t1", cache("warm")),
        ("M1b `par` `njsonschema` `t1`", "M1b", "par", "njsonschema", "t1", cache("warm")),
        ("M1b `par-sgc` `njsonschema` `t1`", "M1b", "par-sgc", "njsonschema", "t1", cache("warm")),
        ("M4 (h) `par` warm `hash_sweep`", "M4", "par", "none", "hash_sweep", cache("warm")),
        ("M5 `st` hop2 `query_p99`", "M5", "st", "none", "query_p99", query_s("hop2")),
        ("M6 `sqlite-file` `build`", "M6", "sqlite-file", "none", "build", NO_SERIES),
        ("M6d `sqlite-file` cold `t1`", "M6d", "sqlite-file", "none", "t1", cache("cold")),
    ]
    rows = []
    w8f: dict[str, dict[str, float]] = defaultdict(dict)
    for label, m, v, lib, metric, ser in w8:
        row = [label]
        for s in SIZES:
            a = res.med("nxt-w8", m, v, lib, s, 5, 3, metric, ser)
            b = res.med("nxt", m, v, lib, s, 5, 3, metric, ser)
            row.append(factor(a, b))
            if a is not None and b:
                w8f[label][s] = a / b
        rows.append(row)
    out += table(["Measurement"] + SIZES, rows)

    def w8_vals(labels: list[str], sizes: list[str] = SIZES) -> list[float]:
        return [w8f[lb][s] for lb in labels for s in sizes if s in w8f[lb]]

    single = w8_vals(["M1 `st` warm `t1`", "M5 `st` hop2 `query_p99`"])
    sql_big = w8_vals(["M6 `sqlite-file` `build`", "M6d `sqlite-file` cold `t1`"], BIG)
    sql_all = w8_vals(["M6 `sqlite-file` `build`", "M6d `sqlite-file` cold `t1`"])
    sgc = w8_vals(["M1 `par-sgc` warm `t1`", "M2 `par-sgc` `rss`", "M1b `par-sgc` `njsonschema` `t1`"])
    alloc = w8_vals(["M1 `par` warm `t1`", "M1b `par` `njsonschema` `t1`"], BIG)
    mem = w8_vals(["M2 `par` `rss`", "M2 `par-sgc` `rss`"])
    hsweep = w8_vals(["M4 (h) `par` warm `hash_sweep`"])
    loads = {hr: [j["load1"] for j in res.jobs.values() if j["hr"] == hr] for hr in ["nxt", "nxt-w8"]}
    out += [
        "",
        (
            f"Factors of the single-threaded paths (M1 `st`, M5): {rng(single)}; of the SQLite models (M6 `build`, "
            f"M6d): {rng(sql_big)} at s1m and s12m, {rng(sql_all)} over all sizes; of `par-sgc` (M1, M2, M1b): "
            f"{rng(sgc)}. Fewer workers do not make the allocation-heavy parallel loads slower: M1 "
            f"`par` and M1b `par` with `njsonschema` have factors of {rng(alloc)} at s1m and s12m (inferred: less "
            f"contention on the workstation-GC heap), and the memory factors (M2) are {rng(mem)}. The M4 (h) "
            f"hash sweep, which allocates almost nothing, has factors of {rng(hsweep)}. By owner decision 4, `nxt` ran "
            f"from {run_span(res, 'nxt')} and `nxt-w8` from {run_span(res, 'nxt-w8')} local time (CET; batch start "
            "to last record), partly during the owner's working day: mean `load1` before the jobs "
            + ", ".join(f"`{hr}` {statistics.mean(v):.1f}" for hr, v in loads.items())
            + " (this includes the benchmark's own parallel load of the previous job)."
        ),
        "",
    ]
    return out


def section_writes(res: Results, vd: Verdicts) -> list[str]:
    """M3 and M6w at shard width 2: tail latencies of large shards."""
    out = [
        "### 6.7 Writes at shard width 2: tail latencies",
        "",
        (
            "At width 2 there are 512 shard files, at width 3 8 192 (M4 `shard_files`); the mean shard is "
            "`hash_bytes` / `shard_files`. M3 `write` without fsync, median p50 and p99 (ms), and M6w `sqlite-file` "
            "p99 per step for `kind` edge (ms), at ratio 5:"
        ),
        "",
    ]
    rows = []
    for hr in HOST_RUNS:
        for s in BIG:
            for w in WIDTHS:
                files = res.med(hr, "M4", "st", "none", s, 5, w, "shard_files")
                hb = res.med(hr, "M4", "par", "none", s, 5, w, "hash_bytes", cache("warm"))
                cells = [hr, s, str(w), kib(hb / files) if hb and files else "-"]
                for f in [False, True]:
                    for p in ["p50", "p99"]:
                        cells.append(
                            med_text(res.med(hr, "M3", "st", "none", s, 5, w, f"write_{p}", kind_s("edge", f)))
                        )
                for step in ["row_update", "shard_read", "shard_write", "total"]:
                    cells.append(
                        med_text(res.med(hr, "M6w", "sqlite-file", "none", s, 5, w, f"{step}_p99", kind_s("edge")))
                    )
                rows.append(cells)
    out += table(
        [
            "Host run",
            "Size",
            "Width",
            "Mean shard KiB",
            "M3 edge p50",
            "M3 edge p99",
            "M3 edge fsync p50",
            "M3 edge fsync p99",
            "M6w `row_update`",
            "M6w `shard_read`",
            "M6w `shard_write`",
            "M6w `total`",
        ],
        rows,
        ["l", "l", "r"] + ["r"] * 9,
    )

    # M3 p99 per host run, size, width, ratio and kind (medians over the runs)
    p99: dict[tuple[str, str, int], list[tuple[float, float]]] = defaultdict(list)
    for hr in HOST_RUNS:
        for s in BIG:
            for w in WIDTHS:
                for r in RATIOS:
                    for k in ["node", "edge"]:
                        a = res.med(hr, "M3", "st", "none", s, r, w, "write_p99", kind_s(k, False))
                        b = res.med(hr, "M3", "st", "none", s, r, w, "write_p99", kind_s(k, True))
                        if a is not None and b is not None:
                            p99[(hr, s, w)].append((a, b))

    def worst(s: str, w: int) -> str:
        return ", ".join(
            f"`{hr}` {lat(max(a for a, _ in p99[(hr, s, w)]))} ms" if p99[(hr, s, w)] else f"`{hr}` n/a"
            for hr in HOST_RUNS
        )

    def above(s: str, w: int) -> str:
        pairs = [ab for hr in HOST_RUNS for ab in p99[(hr, s, w)]]
        return f"{sum(a > b for a, b in pairs)} of {len(pairs)}"

    w3_max = {hr: max((a for s in BIG for a, _ in p99[(hr, s, 3)]), default=None) for hr in HOST_RUNS}
    w3_low = [hr for hr in HOST_RUNS if (w3_max[hr] or 10) < 10]
    t3a = {s: vd.cells[("T3", "(a)", "st", s)] for s in BIG}
    t3c = [
        (sv, s, w, len([c for c in vd.cells[("T3", "(c)", sv, s)] if c[2] == w and c[3] == "fail"]))
        for sv in SQLITE
        for s in BIG
        for w in ["2", "3"]
    ]
    per_col = 3 * len(HOST_RUNS)
    t3c_text = ", ".join(f"{vname(sv)} {s} width {w}: {n} of {per_col}" for sv, s, w, n in t3c if n) or "no cell"
    row_update = [
        statistics.median(v)
        for k, v in res.vals.items()
        if k[1] == "M6w" and k[7] == "row_update_p99" and k[4] in BIG and v
    ]
    t6 = {(s, w): [c for c in vd.cells[("T6", "all", "st", s)] if c[2] == w] for s in BIG for w in ["2", "3"]}
    out += [
        "",
        (
            "M3 without fsync has a low median but single very slow writes at width 2. Highest median p99 without "
            "fsync at s12m, width 2 (over ratios and `kind`): "
            + worst("s12m", 2)
            + ". The p99 without fsync is higher than the p99 of the same writes with fsync in "
            f"{above('s12m', 2)} cells (host run × ratio × `kind`) at s12m, width 2, and in {above('s1m', 2)} at "
            "s1m, width 2. At width 3 the highest median p99 without fsync is "
            + ", ".join(f"`{hr}` {num_na(w3_max[hr], lat)} ms" for hr in HOST_RUNS)
            + (f" (below 10 ms on {code_list(w3_low)})" if w3_low else "")
            + ". T3 (a) (section 4.7, max over `kind`): at s1m it "
            + describe(t3a["s1m"], lat, " ms")
            + "; at s12m it "
            + describe(t3a["s12m"], lat, " ms")
            + ". The records cannot tell the cause of these outliers; candidates (not measured) are (1) write-back "
            "throttling of the kernel when dirty pages pile up without fsync, (2) GC pauses while serializing large "
            "shards, and (3) warm-up of the process: RM 10 runs `m3-nofsync` first in the process, so its first "
            "writes also pay for Tier-0 JIT and on-stack replacement (OSR) of the serializer on multi-MB shards, "
            "while the fsync series runs with warmed code. In M6w the median `row_update_p99` stays at or below "
            f"{num_na(max(row_update, default=None), lat)} ms at s1m and s12m; `total` at width 2 is dominated by "
            f"reading the shard's rows back (`shard_read`). T3 (c) fails in: {t3c_text}. T6 (stat sweep, section "
            "4.10) shows the opposite pattern: "
            + "; ".join(f"{s} width {w}: it {describe(t6[(s, w)], lat, ' ms')}" for s in BIG for w in ["2", "3"])
            + " (512 files at width 2, 8 192 at width 3)."
        ),
        "",
    ]
    return out


def section_cache_anomaly(res: Results, vm_runs: list[str], vms: list[str]) -> list[str]:
    """M6c at s12m: warm jobs slower than cold ones (review finding G1)."""
    out = [
        "### 6.9 Anomaly: M6c at s12m is slower warm than cold",
        "",
        (
            "Warm M6c jobs should not be slower than cold ones, but some are, by far the most at s12m. Per host run "
            "and size: the "
            "number of M6c and M6c-o cells (ratio × width × changed shards, 18 per size) whose median `t1` warm is "
            "higher than cold, the lowest median cold / warm factor of `t1` (with its cell), and the M6c factor of "
            "section 6.4 (10 changed shards, ratio 5, width 3):"
        ),
        "",
    ]

    def cw(hr: str, m: str, s: str, r: int, w: int, n: int, metric: str = "t1") -> tuple[float, float] | None:
        c = res.med(hr, m, "sqlite-file", "none", s, r, w, metric, cache_changes("cold", n))
        wm = res.med(hr, m, "sqlite-file", "none", s, r, w, metric, cache_changes("warm", n))
        return (c, wm) if c is not None and wm else None

    rows = []
    factors: dict[tuple[str, str, str], list[tuple[float, str]]] = defaultdict(list)
    for hr in HOST_RUNS:
        for s in BIG:
            row = [hr, s]
            for m in ["M6c", "M6c-o"]:
                for r in RATIOS:
                    for w in WIDTHS:
                        for n in CHANGES:
                            p = cw(hr, m, s, r, w, n)
                            if p:
                                factors[(hr, m, s)].append((p[0] / p[1], f"r{r}-c{w} {n}"))
                fs = factors[(hr, m, s)]
                low = min(fs) if fs else None  # None: a host run with partial data
                row += [f"{sum(f < 1 for f, _ in fs)} of {len(fs)}", f"{low[0]:.2f} ({low[1]})" if low else "n/a"]
            p = cw(hr, "M6c", s, 5, 3, 10)
            row.append(factor(*p) if p else "-")
            rows.append(row)
    out += table(
        [
            "Host run",
            "Size",
            "M6c warm > cold",
            "M6c lowest cold / warm",
            "M6c-o warm > cold",
            "M6c-o lowest cold / warm",
            "M6c 10 r5-c3",
        ],
        rows,
        ["l", "l", "r", "l", "r", "l", "r"],
    )
    ex = {
        c: res.v("nxt", "M6c", "sqlite-file", "none", "s12m", 3, 2, "apply", cache_changes(c, 1))
        for c in ["cold", "warm"]
    }
    ex_open = {
        c: res.v("nxt", "M6c", "sqlite-file", "none", "s12m", 3, 2, "open", cache_changes(c, 1))
        for c in ["cold", "warm"]
    }
    co = [f for hr in HOST_RUNS for f, _ in factors[(hr, "M6c-o", "s12m")]]
    lowest = [min(factors[(hr, "M6c", "s12m")]) for hr in HOST_RUNS if factors[(hr, "M6c", "s12m")]]
    lowest_changes = sorted({int(cell.split(" ")[1]) for _, cell in lowest})
    co_other = [f for hr in HOST_RUNS if hr not in vm_runs for f, _ in factors[(hr, "M6c-o", "s12m")]]
    co_text = f"{rng(co)} ({rng(co_other)} outside {words(vms)}; " if vms else f"{rng(co)} ("
    out += [
        "",
        (
            "Example: `nxt` s12m-r3-c2, 1 changed shard: `apply` "
            f"{rng(ex['cold'], sec)} s cold against {rng(ex['warm'], sec)} s warm over the runs, while `open` is "
            f"{rng(ex_open['cold'] + ex_open['warm'], sec)} s in both. The effect is not in every cell. At s12m the "
            "lowest "
            "factor of every host run is in a cell with "
            + " or ".join(str(n) for n in lowest_changes)
            + " changed shard"
            + ("" if lowest_changes == [1] else "s")
            + ", where the cold `apply` is short."
        ),
        "",
        (
            "**Hypothesis (not measured):** the launcher copies the prepared cache (`cache.db`, 5.6 to 5.8 GB at "
            "s12m; plan, Task 150.116, measured on the hosts, not in the records) into the work directory with "
            "`shutil.copyfile` and no fsync (`scripts/launcher.py`, line 340). A cold job then "
            "runs the eviction, which calls `fdatasync` on every data file and the cache copy before "
            "`POSIX_FADV_DONTNEED` (`scripts/launcher.py` lines 347 and 348, `scripts/evict.py`), so its copy is on "
            "disk before T0. A warm job only pre-reads the files (lines 349 and 350), so it can start with gigabytes "
            "of dirty pages of the copy. M6c writes to the cache inside the timed `apply` (`BEGIN`, deletes and "
            "inserts, `COMMIT` at `dotnet/SqliteModels.cs` line 225); with `journal_mode = WAL` and `synchronous = "
            "NORMAL` (`sql/pragmas.sql`), `COMMIT` does not sync the WAL, but the "
            "automatic WAL checkpoint that runs at `COMMIT` once the WAL holds 1 000 pages (SQLite default) syncs the "
            "database file, and so would have to write those dirty pages back first, inside the timed region. "
            "Supporting evidence: M6c-o reads the same "
            "copied cache but never writes to it or commits; its cold / warm factors of `t1` at s12m are "
            f"{co_text}M6c down to {num_na(min((f for f, _ in lowest), default=None))}), so warm is "
            f"at most {num_na(1 / min(co) - 1 if co else None, lambda v: f'{100 * v:.0f}')} % slower than cold there."
        ),
        "",
        (
            "**Consequence:** the T1 cache-option verdicts (section 4.3) use cache cold and are probably not "
            "affected. The warm M6c values (sections 3.14 and 3.16) and any comparison of warm M6c across languages "
            "are suspect. The remedy (for example an fsync of the copy, or `fdatasync` before the pre-read) belongs "
            "to the shared launcher (FEAT feat-3-spike-base, README 16: a pull request into `dev` with owner "
            "approval); this spike does not work around it, and the records are kept as measured."
        ),
        "",
    ]
    return out


def python_m6_p99(hr: str, size: str, ratio: int, chars: int, query: str) -> dict[str, list[float]]:
    """M6 `query_p99` of the Python records of one cell per SQLite variant (FEAT feat-2-spike-py; newest batch)."""
    found: dict[str, list[float]] = {}
    for path in sorted((RESULTS / "python" / hr).glob("*.jsonl")):
        per: dict[str, list[float]] = defaultdict(list)
        for line in path.read_text(encoding="utf-8").splitlines():
            if '"measurement":"M6"' not in line or f'"{query}"' not in line:
                continue
            r = json.loads(line)
            if (
                (r["size"], r["ratio"], r["shard_chars"], r["metric"]) == (size, ratio, chars, "query_p99")
                and r["params"]["query"] == query
                and r["status"] == "ok"
            ):
                per[r["variant"]].append(float(r["value"]))
        found.update(per)  # a newer batch replaces the configuration (README 12.1)
    return found


def commit_text(res: Results, hr: str) -> str:
    """The `bench_commit` values of a host run from its records, and the quoted diff note of BENCH_DIFF."""
    mine = sorted(c[:7] for c in res.params[f"{hr} bench_commit"])
    rest = sorted({c[:7] for h in HOST_RUNS if h != hr for c in res.params[f"{h} bench_commit"]})
    text = (
        f"Its records carry `bench_commit` {', '.join(f'`{c}`' for c in mine)} (the other host runs: "
        f"{', '.join(f'`{c}`' for c in rest)})."
    )
    for c in mine:
        if c in BENCH_DIFF:
            text += f" Against `{REVIEW_COMMIT}`, `{c}` changes {BENCH_DIFF[c]}."
        elif c != REVIEW_COMMIT:
            text += f" The diff of `{c}` against `{REVIEW_COMMIT}` is not recorded in this report."
    return text


def section_dgx2(res: Results, vd: Verdicts, envs: dict[str, dict[str, Any]], n: int) -> list[str]:
    """Findings of the host run `dgx2` (aarch64, FEAT feat-5-spike-dgx2), computed from the records where possible."""
    if "dgx2" not in HOST_RUNS:
        return []
    hr0 = "dgx2"
    cores = envs[HOST_OF_RUN[hr0]]["machine"]["cpu"].get("core_types", [])
    core_text = " and ".join(f"{c['count']} {c['model']} (up to {c['max_khz'] / 1e6:.2f} GHz)" for c in cores)
    others = [hr for hr in HOST_RUNS if hr != hr0]
    out = [
        f"### 6.{n} Host run `dgx2` (aarch64)",
        "",
        (
            f"dgx2 is the only aarch64 host, with {core_text} cores (`results/env/dgx2.json`); the "
            "host run `dgx2` uses all logical CPUs without pinning, as `nxt` (also heterogeneous) does (FEAT "
            f"feat-5-spike-dgx2, REQ-001). {commit_text(res, hr0)} Where `dgx2` stands out, the sections above "
            "already show it; this section collects it."
        ),
        "",
    ]

    # (1) M6 neighbours p99 tail at s1m-r5-c3
    q = query_s("neighbours")
    rows = []
    tail: list[str] = []
    py_p99: list[float] = []
    for hr in HOST_RUNS:
        row = [hr]
        for sv in SQLITE:
            pcts = {m: res.v(hr, "M6", sv, "none", "s1m", 5, 3, m, q) for m in ["query_p50", "query_p95", "query_p99"]}
            row += [med_spread(pcts[m], lat) for m in ["query_p50", "query_p95", "query_p99"]]
            p95, p99 = res.med(hr, "M6", sv, "none", "s1m", 5, 3, "query_p95", q), pcts["query_p99"]
            if p95 and p99 and statistics.median(p99) > 20 * p95 and hr not in tail:
                tail.append(hr)
        py = python_m6_p99(hr, "s1m", 5, 3, "neighbours")
        row.append(" / ".join(lat(statistics.median(py[sv])) if py.get(sv) else "-" for sv in SQLITE))
        py_p99 += [statistics.median(py[sv]) for sv in SQLITE if py.get(sv)]
        rows.append(row)
    calm = [hr for hr in HOST_RUNS if hr not in tail]
    arch = {hr: host_arch(envs[HOST_OF_RUN[hr]]) for hr in tail}
    non_arm = [hr for hr in tail if arch[hr] != "aarch64"]
    tail_p99 = [v for hr in tail for sv in SQLITE for v in res.v(hr, "M6", sv, "none", "s1m", 5, 3, "query_p99", q)]

    def p99_at(hrs: list[str], size: str, ratios: list[int]) -> list[float]:
        return [
            v
            for hr in hrs
            for sv in SQLITE
            for r in ratios
            if (v := res.med(hr, "M6", sv, "none", size, r, 3, "query_p99", q)) is not None
        ]

    out += [
        (
            "**M6 neighbours tail at s1m-r5-c3.** C# M6 `query_p50` / `query_p95` / `query_p99` (ms) of the "
            "neighbours query at s1m, ratio 5, width 3, per SQLite variant, and the median `query_p99` of the "
            "Python records of the same cell (`results/python/<host-run>/`, FEAT feat-2-spike-py and FEAT "
            "feat-5-spike-dgx2; `sqlite-mem` / `sqlite-file`):"
        ),
        "",
    ]
    out += table(
        ["Host run"]
        + [f"`{sv}` {m}" for sv in SQLITE for m in ["p50", "p95", "p99"]]
        + ["Python p99 `sqlite-mem` / `sqlite-file`"],
        rows,
        ["l"] + ["r"] * (3 * len(SQLITE) + 1),
    )
    out += [
        "",
        (
            f"On {code_list(tail)} the p99 of every run is {rng(tail_p99, lat)} ms, more than 20 times the p95, "
            f"while p50 and p95 are as on {code_list(calm)}. In the same host runs the s1m p99 at ratios 3 and 10 is "
            f"{rng(p99_at(tail, 's1m', [3, 10]), lat)} ms (other host runs {rng(p99_at(calm, 's1m', [3, 10]), lat)} "
            "ms), so the tail is limited to this cell; it makes T4 (c) fail at s1m on these host runs only (section "
            "6.8)."
            + (
                " "
                + "; ".join(f"{HOST_OF_RUN[hr]} is an {arch[hr]} host" for hr in non_arm)
                + f" ({', '.join(f'`results/env/{HOST_OF_RUN[hr]}.json`' for hr in non_arm)}), so "
                "the tail is not an aarch64 effect."
                if hr0 in tail and non_arm
                else ""
            )
            + (
                f" The Python records of the same cell have a median p99 of {rng(py_p99, lat)} ms on every host run, "
                "so the tail is specific to the C# build."
                if py_p99
                else ""
            )
            + " Its cause is not measured."
        ),
        "",
    ]

    # (2) par against par-sgc
    w = cache("warm")
    pairs = []
    for hr in HOST_RUNS:
        vals = {
            (lib, v): res.med(hr, "M1b", v, lib, "s12m", 5, 3, "t1", w)
            for lib in LIBS
            for v in ["st", "par", "par-sgc"]
        }
        if all(x is not None for x in vals.values()):
            pairs.append((hr, vals))
    workers = {hr: "/".join(sorted(res.params[f"{hr} threads par"])) for hr in HOST_RUNS}
    d_vals = dict(pairs).get(hr0)
    if d_vals:
        njs = [vals[("njsonschema", "par")] / vals[("njsonschema", "par-sgc")] for hr, vals in pairs]
        d_njs = d_vals[("njsonschema", "par")] / d_vals[("njsonschema", "par-sgc")]
        lower = [hr for hr, vals in pairs if vals[("njsonschema", "par")] / vals[("njsonschema", "par-sgc")] < d_njs]
        higher = [hr for hr, vals in pairs if vals[("njsonschema", "par")] / vals[("njsonschema", "par-sgc")] > d_njs]
        rank = [f"above {code_list(lower)}"] * bool(lower) + [f"below {code_list(higher)}"] * bool(higher)
        out += [
            (
                "**`par` against `par-sgc`.** M1b warm `t1` at s12m-r5-c3 (s, median), `par` / `par-sgc`: "
                + "; ".join(
                    f"`{hr}` ({workers[hr]} workers) "
                    + ", ".join(f"`{lib}` {sec(vals[(lib, 'par')])} / {sec(vals[(lib, 'par-sgc')])}" for lib in LIBS)
                    for hr, vals in pairs
                )
                + f". With `njsonschema` the factor on `dgx2` is {d_njs:.2f} (all host runs {rng(njs)})"
                + (": " + " and ".join(rank) if rank else "")
                + (
                    ", so the workstation-GC penalty of section 6.3 (`par` slower than `par-sgc`) is present on `dgx2`"
                    if d_njs > 1
                    else ", so `par` is not slower than `par-sgc` on `dgx2`"
                )
                + ". `par` with `njsonschema` is "
                + ("faster" if d_vals[("njsonschema", "par")] < d_vals[("njsonschema", "st")] else "slower")
                + f" than `st` ({sec(d_vals[('njsonschema', 'st')])} s) on `dgx2`."
            ),
            "",
        ]

    # (3) spread of the warm t1 over the runs
    rows = []
    spread: dict[tuple[str, str], list[float]] = {}
    top_cell: dict[tuple[str, str], tuple[float, tuple[Any, ...]]] = {}
    for hr in HOST_RUNS:
        row = [hr]
        for size in BIG:
            fs = [
                (max(vs) / min(vs), k)
                for k, vs in res.vals.items()
                if k[0] == hr and k[1] in ("M1", "M1b") and k[4] == size and k[7] == "t1" and k[8] == "warm"
                if len(vs) > 1 and min(vs) > 0
            ]
            spread[(hr, size)] = [f for f, _ in fs]
            if not fs:  # a host run with partial data
                row += ["n/a", "n/a"]
                continue
            top_cell[(hr, size)] = top, tk = max(fs)
            row += [
                f"{statistics.median(spread[(hr, size)]):.2f}",
                f"{top:.2f} ({tk[1]} `{tk[2]}` `{tk[3]}` r{tk[5]}-c{tk[6]})",
            ]
        rows.append(row)
    med_sp = {k: statistics.median(v) for k, v in spread.items() if v}

    def widest(size: str) -> str:
        """Where the median spread of `dgx2` stands among the host runs (computed, unrounded)."""
        mine, rest = med_sp.get((hr0, size)), [med_sp[(hr, size)] for hr in others if (hr, size) in med_sp]
        if mine is None or not rest:
            return "n/a"
        if mine > max(rest):
            return "the widest"
        return "equal to the widest" if mine == max(rest) else "not the widest"

    w = cache("warm")
    x, a = DIAG_X925_A725["X925"], DIAG_X925_A725["A725"]
    m1st = res.v(hr0, "M1", "st", "none", *DIAG_X925_A725["cell"], "t1", w)
    m1st_all = [v for r in RATIOS for c in WIDTHS for v in res.v(hr0, "M1", "st", "none", "s1m", r, c, "t1", w)]
    pinned = x["t1"][0]
    if max(m1st_all, default=0) <= pinned:
        vs_x925 = "at or below"
    else:
        vs_x925 = "above" if min(m1st_all) > pinned else "partly above"
    out += [
        (
            "**Spread over the runs.** Per host run and size: the median over the M1 and M1b cells (cache warm) of "
            "max / min of `t1` over the runs, and the highest such factor with its cell:"
        ),
        "",
    ]
    out += table(
        ["Host run", "s1m median", "s1m highest", "s12m median", "s12m highest"], rows, ["l", "r", "l", "r", "l"]
    )
    text = (
        f"The median spread of `dgx2` is {widest('s1m')} at s1m ({num_na(med_sp.get((hr0, 's1m')))}; other host "
        f"runs {rng(med_sp[(hr, 's1m')] for hr in others if (hr, 's1m') in med_sp)}) and {widest('s12m')} at s12m "
        f"({num_na(med_sp.get((hr0, 's12m')))}; other host runs "
        f"{rng(med_sp[(hr, 's12m')] for hr in others if (hr, 's12m') in med_sp)}). "
    )
    hypothesis = ""
    if (hr0, "s1m") in top_cell and top_cell[(hr0, "s1m")][1][1] == "M1b":
        tk = top_cell[(hr0, "s1m")][1]
        var, lib = tk[2], tk[3]
        d_fail = [c for c in fails(vd, "T1", "information (M1b)", f"{var} {lib}", "s1m") if c[0] == hr0]
        fastest = {c: min(res.v(hr0, "M1b", var, lib, "s1m", c[1], int(c[2]), "t1", w)) for c in d_fail}
        x86_m = [
            v
            for hr in others
            for r in RATIOS
            for c in WIDTHS
            if (v := res.med(hr, "M1b", var, lib, "s1m", r, c, "t1", w)) is not None
        ]
        cells_m = [v for r in RATIOS for c in WIDTHS for v in res.v(hr0, "M1b", var, lib, "s1m", r, c, "t1", w)]
        hypothesis = f" Hypothesis (not measured): the slow M1b `{var}` runs had phases on Cortex-A725 cores."
        text += (
            f"Its highest factor at s1m is in M1b `{var}` `{lib}`: the runs of its six cells range from "
            f"{rng(cells_m, sec)} s. "
            + (
                f"T1 including validation (section 6.3) fails for it on `dgx2` in {len(d_fail)} s1m cells ("
                + ", ".join(f"{cell_label(c, sec, ' s')}" for c in d_fail)
                + "); the fastest run of these cells is "
                + rng(list(fastest.values()), sec)
                + f" s, below the 10 s limit in {sum(v < LIMITS['T1']['s1m'] for v in fastest.values())} of "
                + f"{len(fastest)}, and the median of this variant and library on the other host runs at s1m is "
                + rng(x86_m, sec)
                + " s. "
                if d_fail
                else ""
            )
        )
    out += [
        "",
        (
            text
            + "Information outside the records (untimed diagnostic, plan of FEAT feat-5-spike-dgx2, Task 170.145): "
            f"one C# M1 `st` warm job on {DIAG_X925_A725['dataset']}, pinned with `taskset`, took a median `t1` of "
            f"{group(x['t1'][0])} ms ({group(x['t1'][1])} to {group(x['t1'][2])}) on a Cortex-X925 core (cores "
            f"{x['cores']}, up to {x['max_ghz']} GHz) and {group(a['t1'][0])} ms ({group(a['t1'][1])} to "
            f"{group(a['t1'][2])}) on a Cortex-A725 core (cores {a['cores']}, up to {a['max_ghz']} GHz), "
            f"{DIAG_X925_A725['factor']:.2f} times. "
            + (
                f"Unpinned in the records, M1 `st` warm `t1` at {DIAG_X925_A725['dataset']} is "
                f"{med_spread(m1st, ms)} ms, and over all s1m cells {rng(m1st_all, ms)} ms, {vs_x925} the pinned "
                "X925 median."
                if m1st_all
                else "The records of `dgx2` have no M1 `st` warm `t1` at s1m (partial data)."
            )
            + hypothesis
        ),
        "",
    ]

    # (4) the M6c anomaly of section 6.9
    def warm_over_cold(hr: str) -> tuple[list[tuple[float, float, str]], int]:
        found, judged = [], 0
        for r in RATIOS:
            for c in WIDTHS:
                for k in CHANGES:
                    cold = res.med(hr, "M6c", "sqlite-file", "none", "s12m", r, c, "t1", cache_changes("cold", k))
                    warm = res.med(hr, "M6c", "sqlite-file", "none", "s12m", r, c, "t1", cache_changes("warm", k))
                    if cold is not None and warm is not None:
                        judged += 1
                        if warm > cold:
                            found.append((warm, cold, f"r{r}-c{c} {k}"))
        return found, judged

    wc = {hr: warm_over_cold(hr) for hr in HOST_RUNS}
    d_wc, d_judged = wc[hr0]
    top_other = [max(f[0] for f in wc[hr][0]) for hr in others if wc[hr][0]]
    c10 = {
        c: res.med(hr0, "M6c", "sqlite-file", "none", "s12m", 5, 3, "t1", cache_changes(c, 10))
        for c in ["cold", "warm"]
    }
    d_top = max((f[0] for f in d_wc), default=None)
    # "much weaker": the highest warm `t1` of such a cell on `dgx2` is below half of the lowest such value of the
    # other host runs (MUCH_WEAKER); "weaker": below that lowest value.
    if not d_judged:
        verdict = "cannot be judged on `dgx2` (no M6c records at s12m)"
    elif not d_wc:
        verdict = "does not occur on `dgx2`"
    elif top_other and d_top is not None and d_top < MUCH_WEAKER * min(top_other):
        verdict = (
            "is present on `dgx2` but much weaker (its highest warm `t1` is below half of the lowest such value of "
            "the other host runs)"
        )
    elif top_other and d_top is not None and d_top < min(top_other):
        verdict = "is present on `dgx2` but weaker than on the other host runs"
    else:
        verdict = "is present on `dgx2`"
    out += [
        (
            "**The M6c anomaly of section 6.9 on `dgx2`.** "
            + (
                f"At s12m warm M6c is slower than cold in {len(d_wc)} of {d_judged} cells ("
                + ", ".join(f"{cell} changed: {sec(wm)} s warm against {sec(cd)} s cold" for wm, cd, cell in d_wc)
                + f"); the highest warm `t1` of such a cell is {sec(d_top or 0)} s on `dgx2`, against "
                f"{rng(top_other, sec)} s on the other host runs. "
                if d_wc
                else "At s12m no M6c cell is slower warm than cold. "
                if d_judged
                else ""
            )
            + (
                f"In the cell of section 6.4 (r5-c3, 10 changed shards) warm is {sec(c10['warm'])} s against "
                f"{sec(c10['cold'])} s cold. "
                if c10["warm"] is not None and c10["cold"] is not None
                else ""
            )
            + f"So the anomaly {verdict}; issue #11 and the caveat of section 6.9 still apply to the warm M6c values "
            "of `dgx2`."
        ),
        "",
    ]
    return out


def med_text(v: float | None) -> str:
    return lat(v) if v is not None else "-"


# -- section: hash check, APIs, limitations ----------------------------------------------------------------------


def section_hash(final: dict[str, Any] | None, final4: dict[str, Any] | None, base: dict[str, Any]) -> list[str]:
    out = [
        "## 7. Cross-host hash check (README 2, REQ-017)",
        "",
        (
            "`remote_run.py hashes --record results/csharp/hash-check-final.json` recomputed the XXH3-64 of every "
            "dataset file on each host under its per-host lock and compared the "
            + (f"{count_word(len(final['hosts']))} " if final else "")
            + "hash files "
            "(`hash_check.py compare`)."
            + (
                f" Before this report was regenerated with the host run `dgx2`, `remote_run.py hashes --record "
                "results/csharp/hash-check-final-dgx2.json` repeated the check over the "
                f"{count_word(len(final4['hosts']))} hosts of `versions.json` (FEAT feat-5-spike-dgx2, Task "
                "190.100); the three-host record stays unchanged."
                if final4
                else ""
            )
            + " The check of FEAT feat-3-spike-base (`results/shared/hash-check-final.json`) is shown for comparison."
        ),
        "",
    ]
    rows = []
    checks: list[tuple[str, dict[str, Any] | None]] = [
        ("FEAT feat-3-spike-base, Task 160.100", base),
        ("this report (FEAT feat-1-spike-cs)", final),
    ]
    if final4:
        checks.append(("this report, host run `dgx2` (FEAT feat-5-spike-dgx2, Task 190.100)", final4))
    for label, h in checks:
        if h is None:
            rows.append([label, "not recorded yet", "", "", "", "", "", "", ""])
            continue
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
    out += table(
        ["Check", "Time (UTC)", "Commit", "Verdict", "Hosts", "Datasets", "Files", "Bytes", "Problems"],
        rows,
        ["l", "l", "l", "l", "l", "r", "r", "r", "r"],
    )
    if final is not None:
        same = final["hash_files_sha256"] == base["hash_files_sha256"]
        out += [
            "",
            (
                "Compute times: "
                + ", ".join(f"{h} {s} s" for h, s in final["compute_s"].items())
                + ". The rewritten `results/shared/hashes/<host>.json` files are "
                + ("byte-identical to" if same else "DIFFERENT from")
                + " those of FEAT feat-3-spike-base (SHA-256 "
                + (
                    f"`{final['hash_files_sha256'][:16]}...` for all {count_word(len(final['hosts']))}"
                    if isinstance(final["hash_files_sha256"], str)
                    else json.dumps(final["hash_files_sha256"])
                )
                + "), so the datasets did not change between the two checks or during the C# runs."
            ),
        ]
    if final4 is not None:
        same4 = final4["hash_files_sha256"] == base["hash_files_sha256"]
        out += [
            "",
            (
                "Compute times of the check over "
                + count_word(len(final4["hosts"]))
                + " hosts: "
                + ", ".join(f"{h} {s} s" for h, s in final4["compute_s"].items())
                + ". Its hash files are "
                + ("byte-identical to" if same4 else "DIFFERENT from")
                + " those of FEAT feat-3-spike-base (SHA-256 "
                + (
                    f"`{final4['hash_files_sha256'][:16]}...` for all {count_word(len(final4['hosts']))}"
                    if isinstance(final4["hash_files_sha256"], str)
                    else json.dumps(final4["hash_files_sha256"])
                )
                + "), so the datasets did not change during the runs of `dgx2` either, and the datasets on dgx2 "
                "(generated there) are byte-identical to those of the x86 hosts."
            ),
        ]
    out.append("")
    return out


def glibc_text(envs: dict[str, dict[str, Any]]) -> str:
    """'2.43 (nxt, jsys1) and 2.35 (jsys0)': the glibc versions of the hosts, in report order."""
    per: dict[str, list[str]] = defaultdict(list)
    for h in HOSTS:
        per[envs[h]["machine"]["libc"].removeprefix("glibc ")].append(h)
    return words([f"{v} ({', '.join(hs)})" for v, hs in per.items()])


def host_arch(env: dict[str, Any]) -> str:
    """``machine.arch`` of an env file. The captures before FEAT feat-5-spike-dgx2 (the x86 hosts) lack the key; for
    them the architecture is the ``cpu:`` line of the git build options in the same file (``tools.git``)."""
    if "arch" in env["machine"]:
        return env["machine"]["arch"]
    opts = env.get("tools", {}).get("git", {}).get("build_options", [])
    return next((o.removeprefix("cpu: ") for o in opts if o.startswith("cpu: ")), "x86_64")


def section_apis(res: Results, envs: dict[str, dict[str, Any]]) -> list[str]:
    archs = list(dict.fromkeys(host_arch(envs[h]) for h in HOSTS))
    jobs = {hr: sum(1 for j in res.jobs.values() if j["hr"] == hr and j["measurement"] == "M4c") for hr in HOST_RUNS}
    rows = [
        [hr, str(jobs[hr])]
        + (
            [
                str(LOG_FACTS[hr]["jobs"]),
                group(LOG_FACTS[hr]["buffer"]),
                group(LOG_FACTS[hr]["matched"]),
                group(LOG_FACTS[hr]["ignored"]),
                str(LOG_FACTS[hr]["errors"]),
            ]
            if hr in LOG_FACTS
            else ["-"] * 5
        )
        for hr in HOST_RUNS
    ]
    out = [
        "## 8. `stat` API (REQ-006) and `FileSystemWatcher` (REQ-011)",
        "",
        (
            "**`stat`:** M4 part (s), `prep-cache`, M6c and M6c-o read `st_size` and the exact `st_mtime_ns` through "
            f"P/Invoke (`DllImport`, no unsafe code) of the glibc symbol `stat` on {' and '.join(archs)} Linux "
            "(`Posix.cs`). It fills the "
            + (
                "x86_64 `struct stat` (144 bytes; `st_size` at offset 48, `st_mtim` at offset 88)"
                if archs == ["x86_64"]
                else "`struct stat` of the running architecture ("
                + ", ".join(f"{a} {STAT_BYTES[a]} bytes" for a in archs)
                + "; on both `st_size` at offset 48 and `st_mtim` at offset 88; `O_DIRECTORY` per architecture)"
            )
            + " and gives "
            "`st_mtime_ns = tv_sec * 1e9 + tv_nsec`. The symbol exists since glibc 2.33; the hosts have glibc "
            f"{glibc_text(envs)}. The syscall is `newfstatat`, the same as Python's `os.stat` (strace, plan "
            "Phase 130)"
            + (
                ". On aarch64 (dgx2) the offsets and `O_DIRECTORY` were verified at runtime, and `stat` gave the same "
                "`st_size` and `st_mtime_ns` as Python's `os.stat` for all 4 938 files of s10k-r5-c3 (plan of FEAT "
                "feat-5-spike-dgx2, Task 160.100)"
                if "aarch64" in archs
                else ""
            )
            + ". `File.GetLastWriteTimeUtc` (100 ns resolution) is not used for the measured sweeps; the M4 "
            "job checks untimed that `stat` agrees with `FileInfo`."
        ),
        "",
        (
            "**`FileSystemWatcher` (M4c, `lib` `fsw`):** one watcher per directory (`data_dir/nodes`, "
            "`data_dir/edges`, non-recursive), `InternalBufferSize` 65 536 bytes (64 KiB, the documented maximum; "
            "the default is 8 KiB), `NotifyFilter` `FileName | LastWrite | Size`, no name filter; the M4b reload runs "
            "in the event handler. The records hold no event counts; the counts below come from the M4c job logs "
            "(`results/csharp/<host-run>/logs/`, not committed), one log line per job, warm-ups included:"
        ),
        "",
    ]
    out += table(
        [
            "Host run",
            "M4c jobs with records",
            "M4c jobs in the logs",
            "`InternalBufferSize`",
            "Matched events (all `Renamed`)",
            "Ignored events (all on `.tmp`)",
            "`Error` events",
        ],
        rows,
    )
    out += [
        "",
        (
            "No `Error` event (buffer overflow) occurred, and no event on a shard file was ignored, so every M4c "
            "latency was measured on the rename event of the written shard."
        ),
        "",
    ]
    return out


def section_limits(res: Results, envs: dict[str, dict[str, Any]], final4: dict[str, Any] | None) -> list[str]:
    later = sorted(c[:7] for c in res.params["bench_commit"] if not c.startswith(REVIEW_COMMIT))
    later_runs = {
        c: [hr for hr in HOST_RUNS if any(x.startswith(c) for x in res.params[f"{hr} bench_commit"])] for c in later
    }
    py = sorted({envs[h]["sqlite_versions"]["python_sqlite3_cpython"] for h in HOSTS})
    cs = sorted(res.params["sqlite_version"])
    return [
        "## 9. Known limitations",
        "",
        (
            f"- SQLite versions differ between the languages: C# uses SQLite {', '.join(cs)}, bundled with "
            "Microsoft.Data.Sqlite (`SQLitePCLRaw`, `params.sqlite_version` of every SQLite record). The Python "
            "`sqlite3` module reported SQLite "
            + ", ".join(py)
            + " in the environment capture (`results/env/<host>.json`); the Python records of FEAT feat-2-spike-py are "
            "authoritative for its runs. The versions are recorded, not aligned (owner decisions S1 and S2)."
        ),
        (
            "- M6w `old` check: before each timed `row_update`, the untimed `old` check reads the row with "
            "`SELECT updated, shard FROM <table> WHERE id = :id`. This can bring the row's pages into the SQLite page "
            "cache before the timed update; no effect on `sqlite-mem`, for `sqlite-file` it can make `row_update` "
            "slightly faster (plan, Phase 145 decision 4)."
        ),
        (
            "- M6d `sqlite-file` writes `file_size` for cache `cold` as well as `warm`; README 13 requires it for "
            "`warm` only. The cold values are extra records outside the matrix (`check_matrix.py` lists them as "
            "information); this report uses the warm values."
        ),
        *(
            [
                (
                    "- `nxt` ran partly during the day under the owner's own load, by owner decision 4 of 2026-12-14 "
                    "(overriding the "
                    "night-window rules of TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0), in parallel with the jsys runs (from "
                    f"{run_span(res, 'nxt')} local time); `nxt-w8` ran from {run_span(res, 'nxt-w8')}. The launcher "
                    "records the load before each job (`params.machine_load`, section 2); "
                    "there is no other control of background load. nxt is the owner's workstation and jsys0 has other "
                    "users."
                )
            ]
            if {"nxt", "nxt-w8", "jsys0"} <= set(HOST_RUNS)
            else []
        ),
        *(
            f"- {h} is a virtual machine: its cold-cache numbers include the virtual disk, and the hypervisor's page "
            "cache cannot be evicted from inside the VM (section 6.4)."
            for h in vm_hosts(envs)
        ),
        *([f"- Memory watchdog on dgx2: {WATCHDOG_DGX2}"] if "dgx2" in HOST_RUNS else []),
        (
            "- The hybrid values (b) of T1 to T5 are sums (T4, T5: minimum) of separately measured parts, not a "
            "measured hybrid system; M6 values come from width 3 and stand for both widths."
        ),
        (
            "- Five runs per cell (three at s12m); minimum and maximum show the spread, there is no further "
            "statistics. Latency percentiles are per run (README 12.2), so the p99 of a run with few operations is "
            "close to its maximum."
        ),
        (
            "- The `FileSystemWatcher` event counts (section 8) come from local job logs, not from committed records; "
            "the logs are kept on nxt, as in FEAT feat-3-spike-base."
        ),
        "- The data is synthetic (README section 4).",
        (
            "- M6c warm values at s12m are suspect: warm jobs can be slower than cold ones, probably because the "
            "launcher's cache copy is not synced before warm jobs (section 6.9, a hypothesis; the remedy belongs to "
            "the shared launcher)."
        ),
        (
            "- Review findings not fixed (post-implementation review of 2026-12-15): fixing them would change the "
            f"measured code after `bench_commit` `{REVIEW_COMMIT}`"
            + (
                " ("
                + "; ".join(
                    f"against it, the `bench_commit` `{c}` of the host run {code_list(later_runs[c])} changes "
                    + (
                        f"{BENCH_DIFF[c]}, so the findings apply to it as well"
                        if c in BENCH_DIFF
                        else "the measured code in a way not recorded in this report"
                    )
                    for c in later
                )
                + ")"
                if later
                else ""
            )
            + ", so they are recorded here and in the plan instead. (G2) The `jsonschema-net` fixture check validates "
            "the raw JSON of the fixture line, while the timed M1b path validates JSON re-serialized from the parsed "
            "entity (ids written in lowercase `D` format), so an id in uppercase is treated differently in the two "
            "paths. (G3) M6c and M6c-o do not check after ready that the applied changes carry their `new` values. "
            "(G4) M6c has no row-count check after the reconcile. (D3) `Utf8JsonWriter` writes control characters as "
            "`\\u` escapes with uppercase hex digits, where the canonical encoding of RM 5 needs lowercase; latent, "
            "because the data is printable ASCII (`check-identity` and the byte-identity checks pass). (D4) A failed "
            "`prep-cache` job writes a benchmark `failed` record, although RM 9.6 defines `prep-cache` as a job "
            "without records; latent, no `prep-cache` job failed."
        ),
        "",
        "## 10. Sources",
        "",
        "- Records: "
        + "; ".join(
            f"`{hr}/`: " + ", ".join(f"`{n.removesuffix('.jsonl')}`" for n in res.files[hr]) for hr in HOST_RUNS
        )
        + " (under `spike/perf/results/csharp/`).",
        "- Hash checks: `results/csharp/hash-check-final.json`, "
        + ("`results/csharp/hash-check-final-dgx2.json`, " if final4 else "")
        + "`results/shared/hash-check-final.json`.",
        f"- Environments: `spike/perf/results/env/{{{','.join(HOSTS)}}}.json`.",
        "- Generated by `spike/perf/dotnet/results_report.py`.",
        "",
    ]


# -- report ------------------------------------------------------------------------------------------------------


def render() -> str:
    res = Results()
    envs = {h: load_json(RESULTS / "env" / f"{h}.json") for h in HOSTS}
    final_path = CSHARP / "hash-check-final.json"
    final = load_json(final_path) if final_path.exists() else None
    final4_path = CSHARP / "hash-check-final-dgx2.json"
    final4 = load_json(final4_path) if final4_path.exists() and "dgx2" in HOST_RUNS else None  # FEAT feat-5-spike-dgx2
    base = load_json(RESULTS / "shared" / "hash-check-final.json")
    verdicts, vd = section_verdicts(res)
    total: Counter[str] = Counter()
    for (_, model, _, _, _), c in vd.counts.items():
        if not model.startswith("information"):
            total.update(c)
    ok_all = all(res.status[hr]["ok"] == sum(res.status[hr].values()) for hr in HOST_RUNS)
    lines = [
        "# Perf Spike: C# / .NET 10 Results",
        "",
        (
            "FEAT feat-1-spike-cs (REQ-010, Task 160.100)"
            + (
                "; the host run `dgx2` was added by FEAT feat-5-spike-dgx2 (REQ-016, Task 190.120)"
                if "dgx2" in HOST_RUNS
                else ""
            )
            + ". Generated by `spike/perf/dotnet/results_report.py` from the "
            "committed result files; do not edit by hand. This report states measured facts and the threshold "
            "verdicts of README 14; recommendations belong to FEAT feat-4-spike-cmp."
        ),
        "",
        "Summary:",
        "",
        (
            f"- {group(res.records)} records on the host runs {', '.join(f'`{hr}`' for hr in HOST_RUNS)}, "
            + ("all `ok`; no stopped, skipped or failed job" if ok_all else "NOT all `ok`")
            + " (sections 1 and 6.1)."
        ),
        "- Cross-host hash check before the report: "
        + (f"**{final['verdict']}** ({final['time']}, {final['problems']} problems)" if final else "not recorded yet")
        + (
            f"; over the {count_word(len(final4['hosts']))} hosts with dgx2 **{final4['verdict']}** "
            f"({final4['time']}, {final4['problems']} problems)"
            if final4
            else ""
        )
        + " (section 7).",
        "- Judged verdicts T1 to T6 (s1m and s12m; every host run, ratio, width, variant, library and D2 model): "
        + counts_text(total)
        + ". Per threshold and model (details in sections 4 and 5, findings in section 6):",
        "",
    ]
    lines += headline_table(vd)
    lines.append("")
    lines += section_sources(res, envs)
    lines += section_runs(res)
    lines += section_measurements(res)
    lines += verdicts
    lines += section_verdict_summary(vd)
    lines += section_findings(res, vd, envs)
    lines += section_hash(final, final4, base)
    lines += section_apis(res, envs)
    lines += section_limits(res, envs, final4)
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
            print(f"{OUT} is not up to date; run results_report.py", file=sys.stderr)
            return 1
        print(f"{OUT} is up to date")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
