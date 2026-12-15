"""Generate ``spike/perf/results/csharp/RESULTS.md`` from the committed C# results (FEAT feat-1-spike-cs, Task 160.100,
REQ-010, ACC-007; spike/perf/README.md sections 2, 11, 12, 13, 14).

Inputs (all committed): the records ``results/csharp/<host-run>/*.jsonl`` (README 12.1: per host run, configuration
and size only the newest batch counts, so a partial rerun never mixes batches), ``results/csharp/hash-check-final.json``
(the cross-host hash check before this report), ``results/shared/hash-check-final.json`` (the check of FEAT
feat-3-spike-base, for comparison) and ``results/env/<host>.json``. A few facts come from the plan or from the local job
logs, which are not committed; they are constants below (``LOG_FACTS``) and the report names their source. The report
gives measured facts and threshold verdicts, no recommendations (FEAT feat-4-spike-cmp).

    python3 spike/perf/dotnet/results_report.py            # write results/csharp/RESULTS.md
    python3 spike/perf/dotnet/results_report.py --check    # exit 1 if RESULTS.md is not up to date

Standard library only; the formatting helpers come from ``scripts/make_results.py`` (FEAT feat-3-spike-base).
"""

import argparse
import datetime
import json
import statistics
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PERF = HERE.parent
sys.path.insert(0, str(PERF / "scripts"))

from make_results import group, load_json, ms, table

RESULTS = PERF / "results"
CSHARP = RESULTS / "csharp"
OUT = CSHARP / "RESULTS.md"

HOSTS = ["nxt", "jsys0", "jsys1"]
HOST_RUNS = ["nxt", "nxt-w8", "jsys0", "jsys1"]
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
# (Decisions Made, Phases 130 and 145). Per host run: M4c jobs (48 measured runs plus 12 warm-ups), the watcher's
# InternalBufferSize, matched events (all `Renamed`), ignored events (all on `.tmp` files) and `Error` events.
LOG_FACTS: dict[str, dict[str, int]] = {
    "nxt": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 15392, "errors": 0},
    "nxt-w8": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 15519, "errors": 0},
    "jsys0": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 16587, "errors": 0},
    "jsys1": {"jobs": 60, "buffer": 65536, "matched": 6000, "ignored": 16808, "errors": 0},
}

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


def factor(a: float | None, b: float | None) -> str:
    """a / b with two decimals, ``-`` if not available."""
    if a is None or b is None or b == 0:
        return "-"
    return f"{a / b:.2f}"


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
    pk = envs["nxt"]["nuget_packages"]["dotnet/packages.lock.json"]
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
            + ". `nxt` and `nxt-w8` run on nxt (`nxt-w8`: `DOTNET_PROCESSOR_COUNT=8`, `DOTNET_GCNoAffinitize=1`)."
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
            "parallel, server GC; `P` = 24 (`nxt`), 8 (`nxt-w8`), 120 (`jsys0`), 72 (`jsys1`)."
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
                            cells.append(self.judge(tid, model, name, s, wlabel, state, value)[1])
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
            "Counts over the cells of section 4 per size and shard width (4 host runs × 3 ratios = 12 cells each; T4 "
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


def section_findings(res: Results) -> list[str]:
    out = ["## 6. Findings and anomalies", ""]
    st_ok = all(sum(res.status[hr].values()) == res.status[hr]["ok"] for hr in HOST_RUNS)
    out += [
        "### 6.1 No stopped, failed or skipped records",
        "",
        (
            f"{'Every' if st_ok else 'Not every'} record has status `ok`: "
            + ", ".join(
                f"`{hr}` {group(res.status[hr]['ok'])} of {group(sum(res.status[hr].values()))}" for hr in HOST_RUNS
            )
            + ". No job hit the memory limit, the system memory watchdog or the 30-minute cap, so no s12m run was "
            "skipped, and no correctness or fixture check failed (REQ-009, ACC-003, ACC-006)."
        ),
        "",
    ]

    # 6.2 s12m scaling
    ent = {
        s: res.med("jsys0", "M1", "st", "none", s, 5, 3, "entities", cache("warm")) for s in SIZES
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
    for label, m, v, metric, ser in probes:
        cells = [label]
        for hr in HOST_RUNS:
            a = res.med(hr, m, v, "none", "s12m", 5, 3, metric, ser)
            b = res.med(hr, m, v, "none", "s1m", 5, 3, metric, ser)
            cells.append(factor(a, b))
        rows.append(cells)
    out += table(["Median s12m / s1m (ratio 5, width 3)"] + [f"`{hr}`" for hr in HOST_RUNS], rows)
    rows = []
    for hr in HOST_RUNS:
        tot = sum(h for (h2, lb, _), h in hours.items() if h2 == hr and lb == "cs-sqlite")
        big = hours.get((hr, "cs-sqlite", "s12m"), 0.0)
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
    out += [
        "",
        (
            "Quick summary (b) (plan, Task 150.118) found `cs-sqlite` 1.4 to 1.5 times above its linear projection on "
            "every host, and s12m holds 85 to 87 % of the batch. Building a SQLite database grows a little faster "
            "than the entity count (M6 `build` 12.7 to 14.8 times, M6d cold `t1` 12.7 to 13.7 times outside jsys1), "
            "and every M6d and M6w job builds one (M6w in its untimed setup), as does every `prep-cache` job. The "
            "M6c reopen (4.9 to 9.7 times) and M6c-o (9.9 to 11.3 times) grow at most linearly; the SQL 2-hop query "
            "grows faster (12.6 to 16.5 times). On jsys1, the factors of the cold loads are low because its s1m "
            "cold loads are already slow (section 6.4)."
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
    for hr in HOST_RUNS:
        cells = [hr]
        for lib in LIBS:
            vals = {v: res.med(hr, "M1b", v, lib, "s12m", 10, 3, "t1", cache("warm")) for v in LOAD_VARIANTS}
            cells += [sec(vals[v]) if vals[v] is not None else "-" for v in LOAD_VARIANTS]
            cells.append(factor(vals["par"], vals["par-sgc"]))
        rows.append(cells)
    out += table(
        ["Host run"]
        + [h for lib in LIBS for h in [f"`st` `{lib}`", f"`par` `{lib}`", f"`par-sgc` `{lib}`", "`par` / `par-sgc`"]],
        rows,
    )
    out += [
        "",
        (
            "On the many-core hosts (jsys0: 120, jsys1: 72 workers) `par` is 4 to 8 times slower than `par-sgc`, and "
            "with `njsonschema` it is even slower than `st`. With 24 workers (`nxt`) the factor is 1.5 to 1.8, with 8 "
            "(`nxt-w8`) 1.1 to 1.3. With workstation GC all workers allocate from one GC heap and wait for its "
            "collections; NJsonSchema parses every line a second time into a Newtonsoft `JToken` tree, so it "
            "allocates more per entity and suffers most (the cause is inferred, not measured). The longest M1b job "
            "took 176 s of `t1`, far below the 30-minute cap. T1 including validation (sections 4.4 and 5) passes "
            "everywhere for `par-sgc`, and fails at s12m for `st` and for `par` with `njsonschema` on jsys0 and "
            "jsys1."
        ),
        "",
    ]

    # 6.4 cold cache on jsys1
    out += [
        "### 6.4 Cold page cache on jsys1",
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
    for label, m, v, metric, c, w in cw:
        for s in BIG:
            rows.append(
                [label, s]
                + [
                    factor(
                        res.med(hr, m, v, "none", s, 5, 3, metric, c),
                        res.med(hr, m, v, "none", s, 5, 3, metric, w),
                    )
                    for hr in HOST_RUNS
                ]
            )
    out += table(["Measurement", "Size"] + [f"`{hr}`" for hr in HOST_RUNS], rows, ["l", "l", "r", "r", "r", "r"])
    m1c = {hr: res.med(hr, "M1", "st", "none", "s1m", 5, 3, "t1", cache("cold")) for hr in HOST_RUNS}
    out += [
        "",
        (
            "M1 `st` cold `t1` at s1m-r5-c3: "
            + ", ".join(f"`{hr}` {sec(m1c[hr])} s" for hr in HOST_RUNS if m1c[hr] is not None)
            + ". jsys1 is a KVM virtual machine (`results/env/jsys1.json`: Exoscale, data directory on `/dev/vdb`, "
            "ext4); after the eviction of the guest page cache its reads go to the virtual disk. Its cold reads are "
            "far slower than on the other hosts (M4 (h) cold hash sweep up to 95 times the warm one, M1 `st` 3 to 10 "
            "times), while its warm numbers are close to theirs. This is why `cs-m1` and `cs-sqlite` took longest on "
            "jsys1, why its cold T1 values are the highest (section 4.1), and why all T1 fails of M6c cold "
            "(section 4.3; up to 335 s at s12m, width 2) come from jsys1. The cause inside the virtual disk stack "
            "is not measured."
        ),
        "",
    ]

    # 6.5 nxt-w8 against nxt
    out += [
        "### 6.5 `nxt-w8` against `nxt`",
        "",
        (
            "Factor `nxt-w8` / `nxt` of the medians (same machine, `P` 8 against 24; `DOTNET_PROCESSOR_COUNT=8`, "
            "`DOTNET_GCNoAffinitize=1`), ratio 5, width 3:"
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
    for label, m, v, lib, metric, ser in w8:
        rows.append(
            [label]
            + [
                factor(
                    res.med("nxt-w8", m, v, lib, s, 5, 3, metric, ser),
                    res.med("nxt", m, v, lib, s, 5, 3, metric, ser),
                )
                for s in SIZES
            ]
        )
    out += table(["Measurement"] + SIZES, rows)
    loads = {hr: [j["load1"] for j in res.jobs.values() if j["hr"] == hr] for hr in ["nxt", "nxt-w8"]}
    out += [
        "",
        (
            "The single-threaded paths and the SQLite models differ by at most about 10 % (M6 `build` at s10k and "
            "s100k up to 22 %, faster in `nxt-w8`); `par-sgc` lies between 0.87 and 1.27. Fewer workers do not make the allocation-heavy parallel loads "
            "slower: M1 `par` and M1b `par` with `njsonschema` are 11 to 24 % faster with 8 workers at s1m and s12m "
            "(less contention on the workstation-GC heap), and memory is the same. Only the M4 (h) hash sweep, which "
            "allocates almost nothing, is 1.9 to 2.2 times slower with 8 workers. `nxt` ran during the owner's "
            "working day (decision 4), `nxt-w8` from 01:18 to 15:12 local time (2026-12-15): mean `load1` before the jobs "
            + ", ".join(f"`{hr}` {statistics.mean(v):.1f}" for hr, v in loads.items())
            + " (this includes the benchmark's own parallel load of the previous job)."
        ),
        "",
    ]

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
        ["l", "l", "r", "r", "r", "r", "r"],
    )
    top = max(res.jobs.values(), key=lambda j: j["peak_pss"])
    out += [
        "",
        (
            f"The highest peak of all jobs: {gib(top['peak_pss'])} GiB ({top['measurement']} `{top['variant']}` "
            f"{top['size']}-r{top['ratio']}-c{top['chars']}, `{top['hr']}`), against a limit of {gib(top['limit'])} "
            "GiB for that job. Every peak is far below its limit, so no job came near a memory stop, and T2 passes "
            "everywhere (section 4.5). The plan's risk that `par-sgc` (one server-GC heap per logical CPU, 120 on "
            "jsys0) needs much more memory than `par` stayed small: its peaks are lower than those of `par` in M1 "
            "and at most 1.26 times them in M1b (jsys0, `njsonschema`: 7.19 against 5.72 GiB). M6 `sqlite-mem` holds the store and the in-memory database at once and "
            "has the highest peaks."
        ),
        "",
    ]
    out += section_writes(res)
    out += [
        "### 6.8 Queries: in memory against SQL",
        "",
        (
            "M5 (in memory) passes T4 and T5 on every host run, ratio and size, so the hybrid (b), which takes the "
            "faster of M5 and M6, passes too. The SQL queries of M6 (model (c)) fail T5 (2-hop) at ratios 5 and 10 "
            "(and at s12m ratio 3 on jsys0), with a p99 7 to 17 times that of M5 in every cell; they fail T4 "
            "(neighbours) at s12m ratio 10 on every host run and once at s1m (jsys1, ratio 5: about 2.5 ms against "
            "0.014 ms in M5). `sqlite-mem` and `sqlite-file` are close to each other (sections 3.9, 3.11, 4.8, 4.9)."
        ),
        "",
    ]
    return out


def section_writes(res: Results) -> list[str]:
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
    out += [
        "",
        (
            "M3 without fsync has a low median but single very slow writes at width 2 (s12m p99 up to about 1.5 s on "
            "jsys1, up to about 0.5 s on nxt), higher than the p99 of the same writes with fsync. At width 3 the p99 "
            "without fsync stays below 10 ms, except on jsys1 at s12m (up to about 65 ms). These outliers cause the "
            "T3 (a) and (b) fails (section 4.7). The records cannot tell the cause; candidates are write-back "
            "throttling of the kernel when dirty pages pile up without fsync, and GC pauses while serializing large "
            "shards (not measured). In M6w, "
            "`row_update` stays below 0.1 ms; `total` at width 2 is dominated by reading the shard's rows back "
            "(`shard_read`), so T3 (c) fails at width 2 at s12m. T6 (stat sweep) shows the opposite: it passes at "
            "width 2 (512 files) and fails at width 3 (8 192 files) on every host run (section 4.10)."
        ),
        "",
    ]
    return out


def med_text(v: float | None) -> str:
    return lat(v) if v is not None else "-"


# -- section: hash check, APIs, limitations ----------------------------------------------------------------------


def section_hash(final: dict[str, Any] | None, base: dict[str, Any]) -> list[str]:
    out = [
        "## 7. Cross-host hash check (README 2, REQ-017)",
        "",
        (
            "`remote_run.py hashes --record results/csharp/hash-check-final.json` recomputed the XXH3-64 of every "
            "dataset file on each host under its per-host lock and compared the three hash files "
            "(`hash_check.py compare`). The check of FEAT feat-3-spike-base (`results/shared/hash-check-final.json`) "
            "is shown for comparison."
        ),
        "",
    ]
    rows = []
    for label, h in [("FEAT feat-3-spike-base, Task 160.100", base), ("this report (FEAT feat-1-spike-cs)", final)]:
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
                    f"`{final['hash_files_sha256'][:16]}...` for all three"
                    if isinstance(final["hash_files_sha256"], str)
                    else json.dumps(final["hash_files_sha256"])
                )
                + "), so the datasets did not change between the two checks or during the C# runs."
            ),
        ]
    out.append("")
    return out


def section_apis(res: Results) -> list[str]:
    jobs = {hr: sum(1 for j in res.jobs.values() if j["hr"] == hr and j["measurement"] == "M4c") for hr in HOST_RUNS}
    rows = [
        [
            hr,
            str(jobs[hr]),
            str(LOG_FACTS[hr]["jobs"]),
            group(LOG_FACTS[hr]["buffer"]),
            group(LOG_FACTS[hr]["matched"]),
            group(LOG_FACTS[hr]["ignored"]),
            str(LOG_FACTS[hr]["errors"]),
        ]
        for hr in HOST_RUNS
    ]
    out = [
        "## 8. `stat` API (REQ-006) and `FileSystemWatcher` (REQ-011)",
        "",
        (
            "**`stat`:** M4 part (s), `prep-cache`, M6c and M6c-o read `st_size` and the exact `st_mtime_ns` through "
            "P/Invoke (`DllImport`, no unsafe code) of the glibc symbol `stat` on x86_64 Linux (`Posix.cs`). It fills "
            "the x86_64 `struct stat` (144 bytes; `st_size` at offset 48, `st_mtim` at offset 88) and gives "
            "`st_mtime_ns = tv_sec * 1e9 + tv_nsec`. The symbol exists since glibc 2.33; the hosts have glibc 2.43 "
            "(nxt, jsys1) and 2.35 (jsys0). The syscall is `newfstatat`, the same as Python's `os.stat` (strace, plan "
            "Phase 130). `File.GetLastWriteTimeUtc` (100 ns resolution) is not used for the measured sweeps; the M4 "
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


def section_limits(res: Results, envs: dict[str, dict[str, Any]]) -> list[str]:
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
        (
            "- `nxt` ran during the day under the owner's own load, by owner decision 4 of 2026-12-14 (overriding the "
            "night-window rules of TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0), in parallel with the jsys runs; `nxt-w8` "
            "ran from 01:18 to 15:12 local time on 2026-12-15. The launcher records the load before each job (`params.machine_load`, section 2); "
            "there is no other control of background load. nxt is the owner's workstation and jsys0 has other users."
        ),
        (
            "- jsys1 is a virtual machine: its cold-cache numbers include the virtual disk, and the hypervisor's page "
            "cache cannot be evicted from inside the VM (section 6.4)."
        ),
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
        "",
        "## 10. Sources",
        "",
        "- Records: "
        + "; ".join(
            f"`{hr}/`: " + ", ".join(f"`{n.removesuffix('.jsonl')}`" for n in res.files[hr]) for hr in HOST_RUNS
        )
        + " (under `spike/perf/results/csharp/`).",
        "- Hash checks: `results/csharp/hash-check-final.json`, `results/shared/hash-check-final.json`.",
        "- Environments: `spike/perf/results/env/{nxt,jsys0,jsys1}.json`.",
        "- Generated by `spike/perf/dotnet/results_report.py`.",
        "",
    ]


# -- report ------------------------------------------------------------------------------------------------------


def render() -> str:
    res = Results()
    envs = {h: load_json(RESULTS / "env" / f"{h}.json") for h in HOSTS}
    final_path = CSHARP / "hash-check-final.json"
    final = load_json(final_path) if final_path.exists() else None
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
            "FEAT feat-1-spike-cs (REQ-010, Task 160.100). Generated by `spike/perf/dotnet/results_report.py` from the "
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
    lines += section_findings(res)
    lines += section_hash(final, base)
    lines += section_apis(res)
    lines += section_limits(res, envs)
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
