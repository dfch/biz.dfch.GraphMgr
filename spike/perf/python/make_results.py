"""Generate ``results/python/RESULTS.md`` from the committed Python results (FEAT feat-2-spike-py, Task 160.100,
REQ-010, ACC-007; spike/perf/README.md, "RM", sections 9, 12, 13, 14, 15).

Inputs (all committed): the result files ``results/python/<host-run>/*.jsonl`` (RM 12.1: the newest batch wins per
configuration and size, so a partial rerun never mixes batches), ``results/python/hash-check-final.json`` (the
cross-host hash check before this report), ``results/python/hash-check-final-dgx2.json`` (the four-host check before
the report with the host run ``dgx2``, FEAT feat-5-spike-dgx2; read only when ``dgx2`` records exist), the C# records
``results/csharp/<host-run>/*.jsonl`` for two cross-references (the M3 tail and the M6 tail),
``results/shared/datasets.json`` (the Phase 140 hash check of FEAT feat-3-spike-base) and ``results/env/<host>.json``.
Every number in the report comes from these files, except the runtime projections of the quick summaries (a) and (b)
and the wall-clock spans of the plan (constants below, quoted from the plan's Updates). The report states measured
facts and the threshold verdicts of RM 14; it gives no recommendations (FEAT feat-4-spike-cmp).

The host runs are those with Python records (in the order of ``common.HOST_OF_RUN``), the hosts are the hosts of those
host runs, and ``results/env/<host>.json`` is read for these hosts only; so a new host run (``dgx2``, FEAT
feat-5-spike-dgx2) changes the report only once its records exist. Constants quoted from a plan (projections, wall
clock) that a host run does not have yet are shown as ``n/a``, and so is a ratio without data (a host run with
partial data, FEAT feat-5-spike-dgx2 Task 190.120).

    python3 spike/perf/python/make_results.py            # write results/python/RESULTS.md
    python3 spike/perf/python/make_results.py --check    # exit 1 if RESULTS.md is not up to date

Cross-language coupling (FEAT feat-5-spike-dgx2): this generator reads the C# records for its M3 and M6
cross-references, and ``dotnet/results_report.py`` reads these Python records for the M6 tail of its section 6.10. So a
new or changed C# result file can make this ``--check`` fail (and a Python result file the C# one); after any result
change run the ``--check`` of both generators.

Standard library only.
"""

import argparse
import datetime
import json
import statistics
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

PERF = Path(__file__).resolve().parent.parent
RESULTS = PERF / "results"
PYRES = RESULTS / "python"
OUT = PYRES / "RESULTS.md"
sys.path.insert(0, str(PERF / "scripts"))

from common import HOST_OF_RUN

HOST_RUNS = [hr for hr in HOST_OF_RUN if any((PYRES / hr).glob("*.jsonl"))]  # with Python records, README 2 order
HOSTS = list(dict.fromkeys(HOST_OF_RUN[hr] for hr in HOST_RUNS))
NUMBER_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
RM15_PER_RUN_H = (75, 80)  # RM 15 expected Python hours per host run (RM15_TOTAL_H)
SIZES = ["s10k", "s100k", "s1m", "s12m"]
JUDGED = ["s1m", "s12m"]
ENTITIES = {"s10k": 10_000, "s100k": 100_000, "s1m": 1_000_000, "s12m": 12_000_000}
RATIOS = [3, 5, 10]
WIDTHS = [2, 3]
M1_VARIANTS = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp", "cpython-st-json", "cpython-st-slots"]
M1_MAIN = M1_VARIANTS[:5]
M1B_VARIANTS = ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp"]
LIBS = ["jsonschema", "fastjsonschema", "jsonschema-rs"]
ST_VARIANTS = ["cpython-st", "cpython-ft-st"]  # M3, M4b, M5
SQL = ["sqlite-mem", "sqlite-file"]
WATCHERS = ["watchdog", "inotify-simple"]
QUERIES = ["neighbours", "hop2", "hop3"]
CHANGES = [1, 10, 100]
KINDS = ["node", "edge"]
SERIES_KEYS = ("cache", "changes", "fsync", "kind", "query")
PROCESS_KEYS = ("cache", "changes")
GIB = float(2**30)
MIB = float(2**20)

# RM 14 limits per threshold and size, in the unit of the threshold.
LIMITS = {
    "T1": {"s1m": 10.0, "s12m": 60.0},
    "T2": {"s1m": 2.0, "s12m": 16.0},
    "T3": {"s1m": 20.0, "s12m": 50.0},
    "T4": {"s1m": 1.0, "s12m": 5.0},
    "T5": {"s1m": 50.0, "s12m": 500.0},
    "T6": {"s1m": 2.0, "s12m": 2.0},
}
UNITS = {"T1": "s", "T2": "GiB", "T3": "ms", "T4": "ms", "T5": "ms", "T6": "ms"}
WORDS = ["pass", "fail", "stopped", "skipped", "not measured (failed)", "not measured"]

# Quoted from the plan (Updates of 2026-12-14 09:15, 2026-12-16 22:00 and 2026-12-18 08:30), not from records:
# RM 15 estimate per host run, quick summary (a) projection (M1b, rest, total) and summary (b) projection (total).
# `dgx2` (plan of FEAT feat-5-spike-dgx2): summary (a) is the linear projection of Task 180.130 (Updates of 2026-12-18
# 10:48), made as feat-2's summary (a); the column (b) holds its per-batch scaled projection (the role of feat-2's
# summary (b)); the wall clock is the elapsed time of Task 180.140 (Updates of 2026-12-19 18:30).
RM15_TOTAL_H = "about 75 to 80"
RM15_M1B_H = "about 25"
RM15_WORST_H = "about 130"
PROJ_A = {
    "nxt": (12.5, 14.1, 26.6),
    "nxt-w8": (12.5, 14.1, 26.7),
    "jsys0": (14.2, 17.4, 31.6),
    "jsys1": (15.0, 24.0, 39.0),
    "dgx2": (11.1, 14.1, 25.2),
}
PROJ_B = {
    "nxt": "about 33",
    "nxt-w8": "about 33",
    "jsys0": "39.6 (measured; the base of summary (b))",
    "jsys1": "about 50",
    "dgx2": "31.2 (28.7 to 33.5; FEAT feat-5-spike-dgx2, summary (a) scaled per batch)",
}
WALL_H = {"nxt": 32.9, "nxt-w8": 31.7, "jsys0": 39.6, "jsys1": 48.6, "dgx2": 31.0}
# Accepted deviation of the memory watchdog test on dgx2 (FEAT feat-5-spike-dgx2, ACC-004, owner decision of
# 2026-12-16 19:51); quoted from the plan, not in the records.
WATCHDOG_DGX2 = (
    "On `dgx2` it is the other way round (accepted deviation, plan of FEAT feat-5-spike-dgx2, ACC-004): a full PSS "
    "sample costs about 1.8 ms per GiB there (nxt about 16 ms, jsys0 about 6 ms), so the budget spaces the full "
    "samples only from about 5.5 GiB per process tree and takes one at every poll below that; the cost-control test "
    "`large` of `scripts/test_memwatch.py` fails on dgx2 for this reason, while the other four tests pass and the "
    "forced stop works."
)

Row = tuple[str, str, int, int]  # host_run, size, ratio, shard_chars
Value = tuple[str, float | None]  # state ('ok' or a verdict word), value in the threshold unit


# -- formatting --------------------------------------------------------------------------------------------------


def group(n: int) -> str:
    """Integer with a space as thousands separator."""
    return f"{n:,}".replace(",", " ")


def num(v: float) -> str:
    """Three significant digits up to 100, one decimal below 1 000, integers above."""
    a = abs(v)
    if a < 1:
        return f"{v:.3f}"
    if a < 100:
        return f"{v:.2f}"
    if a < 1000:
        return f"{v:.1f}"
    return group(round(v))


def spread(values: list[float], scale: float = 1.0) -> str:
    """Median [min, max] over the runs (RM 9.1); a single value is shown alone."""
    if not values:
        return "n/a"
    xs = [x / scale for x in values]
    if len(xs) == 1:
        return num(xs[0])
    return f"{num(statistics.median(xs))} [{num(min(xs))}, {num(max(xs))}]"


def rng(values: Iterable[float | None]) -> str:
    """'a to b' over the non-null values."""
    xs = [x for x in values if x is not None]
    if not xs:
        return "n/a"
    lo, hi = min(xs), max(xs)
    return num(lo) if num(lo) == num(hi) else f"{num(lo)} to {num(hi)}"


def table(header: list[str], rows: list[list[str]], align: list[str] | None = None) -> list[str]:
    """A Markdown table; align holds 'l' or 'r' per column (default: first column left, others right)."""
    align = align or ["l"] + ["r"] * (len(header) - 1)
    sep = ["---:" if a == "r" else "---" for a in align]
    return ["| " + " | ".join(header) + " |", "|" + "|".join(sep) + "|"] + ["| " + " | ".join(r) + " |" for r in rows]


def counts_text(counts: dict[str, int]) -> str:
    """'pass 12, fail 3' in the fixed word order."""
    parts = [f"{w} {group(counts[w])}" for w in WORDS if counts.get(w)]
    return ", ".join(parts) if parts else "n/a"


def code(names: Iterable[str]) -> str:
    """Comma-separated code spans."""
    return ", ".join(f"`{n}`" for n in names)


def div(a: float | None, b: float | None) -> float | None:
    """a / b, or None when a value is missing or b is 0 (a host run with partial data)."""
    return a / b if a is not None and b else None


def num_or_na(v: float | None) -> str:
    """``num`` or ``n/a`` for a missing value."""
    return num(v) if v is not None else "n/a"


def med(xs: list[float]) -> float | None:
    """Median or None."""
    return statistics.median(xs) if xs else None


# -- inputs ------------------------------------------------------------------------------------------------------


def load_json(path: Path) -> Any:
    """Read a JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def cfg_key(rec: dict[str, Any]) -> tuple[Any, ...]:
    """Configuration and size of a record (RM 9.1, 12.1), without the host run."""
    return (rec["measurement"], rec["variant"], rec["lib"], rec["ratio"], rec["shard_chars"], rec["size"])


def cell_key(rec: dict[str, Any]) -> tuple[Any, ...]:
    """Cell and metric of a record (all series values; the run is the list position)."""
    p = rec["params"]
    return (
        rec["host_run"],
        rec["measurement"],
        rec["variant"],
        rec["lib"],
        rec["size"],
        rec["ratio"],
        rec["shard_chars"],
        rec["metric"],
        *[p[k] for k in SERIES_KEYS],
    )


class Data:
    """The counted Python records of all host runs; the newest batch wins per configuration and size (RM 12.1)."""

    def __init__(self) -> None:
        self.files: dict[str, list[str]] = {}
        self.batches: dict[tuple[str, str], list[dict[str, Any]]] = {}  # (host run, file name) -> counted records
        self.total = 0
        self.superseded = 0
        counted: list[dict[str, Any]] = []
        for hr in HOST_RUNS:
            newest: dict[tuple[Any, ...], tuple[str, list[dict[str, Any]]]] = {}
            names = []
            for path in sorted((PYRES / hr).glob("*.jsonl")):  # batch names sort by start time
                names.append(path.name)
                per_cfg: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
                for line in path.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        rec = json.loads(line)
                        self.total += 1
                        per_cfg[cfg_key(rec)].append(rec)
                for cfg, recs in per_cfg.items():
                    if cfg in newest:
                        self.superseded += len(newest[cfg][1])
                    newest[cfg] = (path.name, recs)  # a later batch replaces the whole configuration and size
            self.files[hr] = names
            for name, recs in newest.values():
                counted += recs
                self.batches.setdefault((hr, name), []).extend(recs)
        self.records = counted
        self.idx: dict[tuple[Any, ...], list[dict[str, Any]]] = defaultdict(list)
        self.bad: list[dict[str, Any]] = []
        for rec in counted:
            if rec["status"] == "ok":
                self.idx[cell_key(rec)].append(rec)
            else:
                self.bad.append(rec)

    def recs(self, row: Row, meas: str, var: str, lib: str, metric: str, **series: Any) -> list[dict[str, Any]]:
        """The ok records of one cell and metric, over the runs."""
        hr, size, ratio, chars = row
        return self.idx.get((hr, meas, var, lib, size, ratio, chars, metric, *[series.get(k) for k in SERIES_KEYS]), [])

    def vals(self, row: Row, meas: str, var: str, lib: str, metric: str, field: str | None = None, **series: Any):
        """Values (or ``params[field]``) of the ok records of one cell and metric, over the runs."""
        return [
            float(r["params"][field] if field else r["value"]) for r in self.recs(row, meas, var, lib, metric, **series)
        ]

    def blocked(self, row: Row, meas: str, var: str, lib: str, metric: str, **series: Any) -> str | None:
        """Status of a non-ok record that covers the cell (RM 12.2), or None."""
        hr, size, ratio, chars = row
        for r in self.bad:
            p = r["params"]
            if (r["host_run"], r["variant"], r["lib"], r["size"], r["ratio"], r["shard_chars"]) != (
                hr,
                var,
                lib,
                size,
                ratio,
                chars,
            ):
                continue
            if any(p[k] is not None and p[k] != series.get(k) for k in PROCESS_KEYS):
                continue
            if r["measurement"] == meas:
                if r["metric"] == "run":
                    return r["status"]
                if r["metric"] == metric and all(p[k] in (None, series.get(k)) for k in SERIES_KEYS):
                    return r["status"]
            elif meas == "M2" and r["measurement"] == "M1" and r["metric"] == "run" and p["cache"] == "warm":
                return r["status"]
        return None

    def get(self, row: Row, meas: str, var: str, lib: str, metric: str, field: str | None = None, **series: Any):
        """(state, median over the runs) of one cell and metric; state is 'ok' or a verdict word (RM 14)."""
        b = self.blocked(row, meas, var, lib, metric, **series)
        if b:
            return ("not measured (failed)" if b == "failed" else b), None
        xs = self.vals(row, meas, var, lib, metric, field, **series)
        if not xs:
            return "not measured", None
        return "ok", statistics.median(xs)

    def cell_median(self, row: Row, meas: str, var: str, lib: str, metric: str, **series: Any) -> float | None:
        """Median of the ok values of one cell (None if there are none)."""
        return med(self.vals(row, meas, var, lib, metric, **series))


def rows(sizes: list[str] = SIZES, widths: list[int] = WIDTHS, ratios: list[int] = RATIOS) -> list[Row]:
    """Host run x size x ratio x width, in report order."""
    return [(hr, s, r, c) for hr in HOST_RUNS for s in sizes for r in ratios for c in widths]


def m1_applies(var: str, row: Row) -> bool:
    """RM 13: ``cpython-st-slots`` runs at s1m and s12m, ratio 5, width 3 only."""
    return var != "cpython-st-slots" or (row[1] in ("s1m", "s12m") and row[2] == 5 and row[3] == 3)


# -- measurement tables ------------------------------------------------------------------------------------------

Col = tuple[str, Callable[[Row], str]]


def col(d: Data, header: str, scale: float, meas: str, var: str, lib: str, metric: str, **series: Any) -> Col:
    """A table column showing median [min, max] of one metric per row."""
    return header, lambda row: spread(d.vals(row, meas, var, lib, metric, **series), scale)


def mtable(row_list: list[Row], cols: list[Col]) -> list[str]:
    """A measurement table: host run, size, ratio, width, then one column per metric or variant."""
    out = []
    for row in row_list:
        out.append([row[0], row[1], str(row[2]), str(row[3])] + [fn(row) for _, fn in cols])
    return table(
        ["Host run", "Size", "Ratio", "Width"] + [h for h, _ in cols], out, ["l", "l", "r", "r"] + ["r"] * len(cols)
    )


def section_measurements(d: Data) -> list[str]:
    """Section 3: every measurement, median [min, max] over the runs."""
    s = 1000.0
    out = [
        "## 3. Measurements",
        "",
        (
            "Every cell shows the median over the runs and, in brackets, the minimum and maximum (5 runs, 3 at s12m; "
            "RM 9.1). Latencies are the per-run percentiles of the operations of one run (RM 12.2), then the median "
            "over the runs. s = seconds, ms = milliseconds, GiB = 2^30 bytes, MiB = 2^20 bytes. Variants (RM 12.3): "
            "`cpython-st` CPython 3.14 (GIL) with orjson, single-threaded; `cpython-pp` the same with a `forkserver` "
            "process pool of `P` workers; `cpython-ft-st` CPython 3.14t (free-threaded) with stdlib `json`, "
            "single-threaded; `cpython-ft-tp` the same with a thread pool of `P` threads; `cpython-st-json` CPython "
            "3.14 (GIL) with stdlib `json`; `cpython-st-slots` `cpython-st` with `__slots__` classes and int ids "
            "(s1m and s12m, ratio 5, width 3 only); `sqlite-mem` and `sqlite-file` `sqlite3` on CPython 3.14 (GIL) "
            "with orjson. `P` = " + ", ".join(f"{p} (`{hr}`)" for hr, p in parallelism(d).items()) + "."
        ),
        "",
    ]
    n = 1

    def head(title: str, note: str | None = None) -> None:
        nonlocal n
        out.extend([f"### 3.{n} {title}", ""])
        if note:
            out.extend([note, ""])
        n += 1

    for cache in ["cold", "warm"]:
        head(f"M1 load: `t1` (s), cache {cache}")
        cols = [col(d, f"`{v}`", s, "M1", v, "none", "t1", cache=cache) for v in M1_MAIN]
        out += mtable(rows(), cols) + [""]
    head(
        "M1 phases at s1m and s12m (s), cache warm: `parse_phase` / `index_phase`",
        "`cpython-pp`: the parse phase includes the pool start with `forkserver`, pickling and unpickling (RM 10); "
        "`worker_parse_sum` is the summed parse time of the workers.",
    )
    cols = []
    for v in M1_MAIN:
        cols.append(col(d, f"`{v}` parse", s, "M1", v, "none", "parse_phase", cache="warm"))
        cols.append(col(d, f"`{v}` index", s, "M1", v, "none", "index_phase", cache="warm"))
    cols.append(
        col(d, "`cpython-pp` `worker_parse_sum`", s, "M1", "cpython-pp", "none", "worker_parse_sum", cache="warm")
    )
    out += mtable(rows(JUDGED), cols) + [""]
    head(
        "M2 memory after load (GiB): `rss`, and `peak_pss_bytes` of `cpython-pp`",
        "`rss` = `VmRSS` after `gc.collect()` and `gc.freeze()` in the M1 warm job; for `cpython-pp` it is the parent "
        "after the pool shut down, and T2 uses the job's tree PSS peak `params.peak_pss_bytes` of the same record "
        "(RM 14), shown in the last column.",
    )
    cols = [col(d, f"`{v}`", GIB, "M2", v, "none", "rss", cache="warm") for v in M1_MAIN]
    cols.append(
        (
            "`cpython-pp` PSS peak",
            lambda row: spread(d.vals(row, "M2", "cpython-pp", "none", "rss", "peak_pss_bytes", cache="warm"), GIB),
        )
    )
    out += mtable(rows(), cols) + [""]
    head("M2 `post_load_gc` (s): `gc.collect()` plus `gc.freeze()` after ready, s1m and s12m")
    cols = [col(d, f"`{v}`", s, "M2", v, "none", "post_load_gc", cache="warm") for v in M1_MAIN]
    out += mtable(rows(JUDGED), cols) + [""]
    head(
        "`cpython-st-slots` (REQ-014, information) against `cpython-st`, ratio 5, width 3",
        "M1 `t1` (s) cold and warm, M2 `rss` (GiB).",
    )
    cols = []
    for v in ["cpython-st", "cpython-st-slots"]:
        cols.append(col(d, f"`{v}` `t1` cold", s, "M1", v, "none", "t1", cache="cold"))
        cols.append(col(d, f"`{v}` `t1` warm", s, "M1", v, "none", "t1", cache="warm"))
        cols.append(col(d, f"`{v}` `rss`", GIB, "M2", v, "none", "rss", cache="warm"))
    out += mtable(rows(JUDGED, [3], [5]), cols) + [""]
    for lib in LIBS:
        head(f"M1b load with schema validation: `t1` (s), cache warm, `{lib}`")
        cols = [col(d, f"`{v}`", s, "M1b", v, lib, "t1", cache="warm") for v in M1B_VARIANTS]
        out += mtable(rows(), cols) + [""]
    head(
        "M1b at s12m: `validate_sum` and `schema_prepare` (s), cache warm",
        "`validate_sum` sums the validation time over the shards; in `cpython-pp` and `cpython-ft-tp` it sums the "
        "busy time of all workers or threads, so it grows with contention. `schema_prepare` is the maximum over all "
        "preparations of the job (parent and workers or threads), `fastjsonschema` compile and `jsonschema` "
        "`check_schema` included. `convert_sum` is not written (no library has a separable conversion step).",
    )
    for lib in LIBS:
        out += [f"`{lib}`:", ""]
        cols = []
        for v in M1B_VARIANTS:
            cols.append(col(d, f"`{v}` validate", s, "M1b", v, lib, "validate_sum", cache="warm"))
        for v in M1B_VARIANTS:
            cols.append(col(d, f"`{v}` prepare", s, "M1b", v, lib, "schema_prepare", cache="warm"))
        out += mtable(rows(["s12m"]), cols) + [""]
    head("M3 single write, `write_p99` (ms), without and with fsync, per `kind`")
    cols = []
    for v in ST_VARIANTS:
        for fs in [False, True]:
            for k in KINDS:
                label = f"`{v}` {'fsync' if fs else 'no fsync'} {k}"
                cols.append(col(d, label, 1.0, "M3", v, "none", "write_p99", fsync=fs, kind=k))
    out += mtable(rows(JUDGED), cols) + [""]
    head("M3 single write, `write_p50` (ms), without fsync, per `kind`")
    cols = [
        col(d, f"`{v}` {k}", 1.0, "M3", v, "none", "write_p50", fsync=False, kind=k) for v in ST_VARIANTS for k in KINDS
    ]
    out += mtable(rows(JUDGED), cols) + [""]
    head(
        "M4 change detection: part (s) `cpython-st` (ms) and part (h) `hash_sweep` (ms)",
        "Part (s): one `stat` sweep over the known shard file list (`stat_sweep`) and one XXH3-64 hash of the median "
        "shard (`hash_one`). Part (h): one full hash sweep with `P` workers; in `cpython-pp` the pool start-up is "
        "inside the timing (decision 11).",
    )
    cols = [
        col(d, "`stat_sweep_p50`", 1.0, "M4", "cpython-st", "none", "stat_sweep_p50"),
        col(d, "`stat_sweep_p99`", 1.0, "M4", "cpython-st", "none", "stat_sweep_p99"),
        col(d, "`hash_one_p99`", 1.0, "M4", "cpython-st", "none", "hash_one_p99"),
        (
            "`shard_files`",
            lambda row: ", ".join(
                group(int(x)) for x in sorted(set(d.vals(row, "M4", "cpython-st", "none", "shard_files")))
            ),
        ),
    ]
    for v in ["cpython-pp", "cpython-ft-tp"]:
        for cache in ["cold", "warm"]:
            cols.append(col(d, f"`{v}` {cache}", 1.0, "M4", v, "none", "hash_sweep", cache=cache))
    out += mtable(rows(JUDGED), cols) + [""]
    head("M4b reload one shard, `reload_p50` / `reload_p99` (ms)")
    cols = []
    for v in ST_VARIANTS:
        cols.append(col(d, f"`{v}` p50", 1.0, "M4b", v, "none", "reload_p50"))
        cols.append(col(d, f"`{v}` p99", 1.0, "M4b", v, "none", "reload_p99"))
    out += mtable(rows(), cols) + [""]
    head("M4c watcher latency, `cpython-st` (ms): `notify` and `notify_reload`, p50 / p99")
    cols = []
    for lib in WATCHERS:
        for m in ["notify_p50", "notify_p99", "notify_reload_p50", "notify_reload_p99"]:
            cols.append(col(d, f"`{lib}` `{m}`", 1.0, "M4c", "cpython-st", lib, m))
    out += mtable(rows(JUDGED), cols) + [""]
    head(
        "M5 traversal in memory, `query_p50` / `query_p99` (ms), width 3",
        "M5 runs at width 3 only; its results stand for both widths (RM 10).",
    )
    cols = []
    for v in ST_VARIANTS:
        for q in QUERIES:
            cols.append(col(d, f"`{v}` {q} p50", 1.0, "M5", v, "none", "query_p50", query=q))
            cols.append(col(d, f"`{v}` {q} p99", 1.0, "M5", v, "none", "query_p99", query=q))
    out += mtable(rows(widths=[3]), cols) + [""]
    head(
        "M6 SQLite built from the store, width 3: `build` (s), `rss_delta` and `file_size` (MiB)",
        "`rss_delta` = `VmRSS` after the build minus before it, both after `gc.collect()`; `file_size` = database plus "
        "`-wal` and `-journal` right after the build (`sqlite-file`).",
    )
    cols = []
    for v in SQL:
        cols.append(col(d, f"`{v}` build", s, "M6", v, "none", "build"))
        cols.append(col(d, f"`{v}` `rss_delta`", MIB, "M6", v, "none", "rss_delta"))
    cols.append(col(d, "`sqlite-file` `file_size`", MIB, "M6", "sqlite-file", "none", "file_size"))
    out += mtable(rows(widths=[3]), cols) + [""]
    head("M6 SQL queries, `query_p50` / `query_p99` (ms), width 3")
    cols = []
    for v in SQL:
        for q in QUERIES:
            cols.append(col(d, f"`{v}` {q} p50", 1.0, "M6", v, "none", "query_p50", query=q))
            cols.append(col(d, f"`{v}` {q} p99", 1.0, "M6", v, "none", "query_p99", query=q))
    out += mtable(rows(widths=[3]), cols) + [""]
    head(
        "M6d SQLite-only model: `t1` (s) cold and warm, `rss` (GiB, warm) and `file_size` (MiB, warm)",
        "`sqlite-file` also writes `file_size` with cache cold (not required by RM 13; not shown).",
    )
    cols = []
    for v in SQL:
        cols.append(col(d, f"`{v}` cold", s, "M6d", v, "none", "t1", cache="cold"))
        cols.append(col(d, f"`{v}` warm", s, "M6d", v, "none", "t1", cache="warm"))
        cols.append(col(d, f"`{v}` `rss`", GIB, "M6d", v, "none", "rss", cache="warm"))
    cols.append(col(d, "`sqlite-file` `file_size`", MIB, "M6d", "sqlite-file", "none", "file_size", cache="warm"))
    out += mtable(rows(), cols) + [""]
    for v in SQL:
        head(f"M6w SQLite write path, p99 (ms) per `kind`, `{v}`")
        cols = []
        for k in KINDS:
            for m in ["row_update", "shard_read", "shard_write", "total"]:
                cols.append(col(d, f"{k} `{m}`", 1.0, "M6w", v, "none", f"{m}_p99", kind=k))
        out += mtable(rows(), cols) + [""]
    for meas, what in [("M6c", "reopen a SQLite cache"), ("M6c-o", "objects from a SQLite cache")]:
        head(f"{meas} {what}: `t1` (s), `sqlite-file`, per cache and changed shards")
        cols = [
            col(d, f"{cache} {ch}", s, meas, "sqlite-file", "none", "t1", cache=cache, changes=ch)
            for cache in ["cold", "warm"]
            for ch in CHANGES
        ]
        out += mtable(rows(), cols) + [""]
    head("M6c and M6c-o phases at s12m, cache cold, 10 changed shards (s)")
    cols = [
        col(d, f"M6c `{m}`", s, "M6c", "sqlite-file", "none", m, cache="cold", changes=10)
        for m in ["open", "stat_sweep", "apply"]
    ] + [
        col(d, f"M6c-o `{m}`", s, "M6c-o", "sqlite-file", "none", m, cache="cold", changes=10)
        for m in ["read_rows", "stat_sweep", "apply"]
    ]
    out += mtable(rows(["s12m"]), cols) + [""]
    return out


# -- thresholds --------------------------------------------------------------------------------------------------


def total(parts: list[Value], op: Callable[[list[float]], float] = sum) -> Value:
    """Combine parts: the first non-ok part decides, else op over the values."""
    for state, value in parts:
        if state != "ok" or value is None:
            return state, None
    return "ok", op([v for _, v in parts if v is not None])


def scaled(v: Value, scale: float) -> Value:
    """Divide the value of a (state, value) pair."""
    return v[0], (None if v[1] is None else v[1] / scale)


class Spec:
    """One verdict column: threshold, model, name and the value of a row (RM 14)."""

    def __init__(
        self,
        t: str,
        model: str,
        name: str,
        fn: Callable[[Row], Value],
        applies: Callable[[Row], bool] = lambda row: True,
        both: bool = False,
    ) -> None:
        self.t, self.model, self.name, self.fn, self.applies, self.both = t, model, name, fn, applies, both


def specs(d: Data) -> list[Spec]:
    """All verdict columns of RM 14 for the Python variants (T1 to T6, every D2 model)."""

    def w3(row: Row) -> Row:
        return row[0], row[1], row[2], 3

    def t1a(v: str) -> Callable[[Row], Value]:
        return lambda row: scaled(d.get(row, "M1", v, "none", "t1", cache="cold"), 1000.0)

    def t2a(v: str) -> Callable[[Row], Value]:
        field = "peak_pss_bytes" if v == "cpython-pp" else None
        return lambda row: scaled(d.get(row, "M2", v, "none", "rss", field, cache="warm"), GIB)

    def t3a(v: str) -> Callable[[Row], Value]:
        return lambda row: total([d.get(row, "M3", v, "none", "write_p99", fsync=False, kind=k) for k in KINDS], max)

    def t3b(v: str, q: str) -> Callable[[Row], Value]:
        return lambda row: total(
            [
                total(
                    [
                        d.get(row, "M3", v, "none", "write_p99", fsync=False, kind=k),
                        d.get(row, "M6w", q, "none", "row_update_p99", kind=k),
                    ]
                )
                for k in KINDS
            ],
            max,
        )

    def t3c(q: str) -> Callable[[Row], Value]:
        return lambda row: total([d.get(row, "M6w", q, "none", "total_p99", kind=k) for k in KINDS], max)

    def q5(v: str, query: str) -> Callable[[Row], Value]:
        return lambda row: d.get(w3(row), "M5", v, "none", "query_p99", query=query)

    def q6(q: str, query: str) -> Callable[[Row], Value]:
        return lambda row: d.get(w3(row), "M6", q, "none", "query_p99", query=query)

    out: list[Spec] = []
    for v in M1_VARIANTS:
        out.append(Spec("T1", "(a)", f"`{v}`", t1a(v), lambda row, v=v: m1_applies(v, row)))
    for q in SQL:
        out.append(
            Spec(
                "T1", "(c)", f"`{q}`", lambda row, q=q: scaled(d.get(row, "M6d", q, "none", "t1", cache="cold"), 1000.0)
            )
        )
    for q in SQL:
        for v in M1_VARIANTS:
            out.append(
                Spec(
                    "T1",
                    "(b)",
                    f"`{v}+{q}`",
                    lambda row, v=v, q=q: total(
                        [t1a(v)(row), scaled(d.get(w3(row), "M6", q, "none", "build"), 1000.0)]
                    ),
                    lambda row, v=v: m1_applies(v, row),
                )
            )
    for meas in ["M6c", "M6c-o"]:
        out.append(
            Spec(
                "T1",
                "cache options",
                f"{meas} `sqlite-file`",
                lambda row, m=meas: scaled(
                    d.get(row, m, "sqlite-file", "none", "t1", cache="cold", changes=10), 1000.0
                ),
            )
        )
    for lib in LIBS:
        for v in M1B_VARIANTS:
            out.append(
                Spec(
                    "T1",
                    "information (M1b)",
                    f"`{v}` `{lib}`",
                    lambda row, v=v, lib=lib: scaled(d.get(row, "M1b", v, lib, "t1", cache="warm"), 1000.0),
                )
            )
    for v in M1_VARIANTS:
        out.append(Spec("T2", "(a)", f"`{v}`", t2a(v), lambda row, v=v: m1_applies(v, row)))
    for q in SQL:
        out.append(
            Spec("T2", "(c)", f"`{q}`", lambda row, q=q: scaled(d.get(row, "M6d", q, "none", "rss", cache="warm"), GIB))
        )
    for q in SQL:
        for v in M1_VARIANTS:
            out.append(
                Spec(
                    "T2",
                    "(b)",
                    f"`{v}+{q}`",
                    lambda row, v=v, q=q: total(
                        [t2a(v)(row), scaled(d.get(w3(row), "M6", q, "none", "rss_delta"), GIB)]
                    ),
                    lambda row, v=v: m1_applies(v, row),
                )
            )
    for v in ST_VARIANTS:
        out.append(Spec("T3", "(a)", f"`{v}`", t3a(v)))
    for v in ST_VARIANTS:
        for q in SQL:
            out.append(Spec("T3", "(b)", f"`{v}+{q}`", t3b(v, q)))
    for q in SQL:
        out.append(Spec("T3", "(c)", f"`{q}`", t3c(q)))
    for t, query in [("T4", "neighbours"), ("T5", "hop2")]:
        for v in ST_VARIANTS:
            out.append(Spec(t, "(a)", f"`{v}`", q5(v, query), both=True))
        for v in ST_VARIANTS:
            for q in SQL:
                out.append(
                    Spec(
                        t,
                        "(b)",
                        f"`{v}+{q}`",
                        lambda row, v=v, q=q, qu=query: total([q5(v, qu)(row), q6(q, qu)(row)], min),
                        both=True,
                    )
                )
        for q in SQL:
            out.append(Spec(t, "(c)", f"`{q}`", q6(q, query), both=True))
    out.append(Spec("T6", "all", "`cpython-st`", lambda row: d.get(row, "M4", "cpython-st", "none", "stat_sweep_p99")))
    return out


class Verdict:
    """The verdict of one spec and row."""

    def __init__(self, spec: Spec, row: Row) -> None:
        self.spec, self.row = spec, row
        self.applies = spec.applies(row)
        self.word = "n/a"
        self.value: float | None = None
        self.ratio: float | None = None
        if not self.applies:
            return
        state, value = spec.fn(row)
        limit = LIMITS[spec.t][row[1]]
        if state != "ok" or value is None:
            self.word = state
            return
        self.value = value
        self.ratio = value / limit
        self.word = "pass" if value <= limit else "fail"

    def text(self) -> str:
        """'pass 1.85 (+8.15; 0.19)': verdict, value, (limit minus value; value / limit)."""
        if self.value is None or self.ratio is None:
            return self.word
        margin = LIMITS[self.spec.t][self.row[1]] - self.value
        sign = "+" if margin >= 0 else "-"
        return f"{self.word} {num(self.value)} ({sign}{num(abs(margin))}; {self.ratio:.2f})"


def judged_rows(both: bool) -> list[Row]:
    """Rows of the verdict tables: s1m and s12m; M5/M6-based thresholds use width 3 for both widths."""
    return rows(JUDGED, [3] if both else WIDTHS)


def vtable(group: list[Spec]) -> list[str]:
    """One verdict table: rows host run, size, ratio, width; one column per spec."""
    both = group[0].both
    out = []
    for row in judged_rows(both):
        cells = [Verdict(sp, row) for sp in group]
        if not any(c.applies for c in cells):
            continue
        width = "3 (both)" if both else str(row[3])
        out.append([row[0], row[1], str(row[2]), width] + [c.text() for c in cells])
    header = ["Host run", "Size", "Ratio", "Width"] + [f"{sp.model} {sp.name}" for sp in group]
    return table(header, out, ["l", "l", "r", "l"] + ["l"] * len(group))


def section_verdicts(all_specs: list[Spec]) -> list[str]:
    """Section 4: verdict tables per threshold."""

    def sel(t: str, models: list[str], filt: Callable[[Spec], bool] = lambda sp: True) -> list[Spec]:
        return [sp for m in models for sp in all_specs if sp.t == t and sp.model == m and filt(sp)]

    lim = "; ".join(
        f"{t} s1m {num(LIMITS[t]['s1m'])}, s12m {num(LIMITS[t]['s12m'])} {UNITS[t]}" for t in sorted(LIMITS)
    )
    out = [
        "## 4. Threshold verdicts T1 to T6",
        "",
        (
            "RM 14, s1m and s12m only; s10k and s100k show scaling and are not judged. Value = median over the runs of "
            'the cell; sums are sums of medians; "max over `kind`" and "the faster of" are taken over those medians. '
            "Each cell: verdict, value, (margin = limit minus value; value / limit). Verdict words: pass, fail, "
            "stopped, skipped, not measured; n/a = the cell is not in RM 13 (`cpython-st-slots` outside ratio 5, "
            "width 3). D2 models: (a) objects only, (b) hybrid (objects plus SQLite index), (c) SQLite only. **The "
            "hybrid values (b) are sums of separately measured parts and are an approximation (RM 14).** Composite "
            "names `<load variant>+<sqlite variant>` appear only in this report (RM 12.3). M5 and M6 run at width 3 "
            "only; their value stands for both widths, and so does the M6 part of every hybrid value (RM 10, 14). T2 "
            "of `cpython-pp` uses `params.peak_pss_bytes` of its M2 `rss` record (the tree PSS peak of the M1 warm "
            "job), also inside its hybrid values."
        ),
        "",
        f"Limits: {lim}.",
        "",
    ]
    n = 1

    def emit(title: str, group: list[Spec], note: str | None = None) -> None:
        nonlocal n
        out.extend([f"### 4.{n} {title}", ""])
        if note:
            out.extend([note, ""])
        out.extend(vtable(group) + [""])
        n += 1

    emit("T1 cold start until queries work: (a) M1 `t1` cold, (c) M6d `t1` cold (s)", sel("T1", ["(a)", "(c)"]))
    for q in SQL:
        emit(
            f"T1 (b) hybrid with `{q}`: M1 `t1` cold + M6 `build` (s, approximation)",
            sel("T1", ["(b)"], lambda sp, q=q: sp.name.endswith(f"+{q}`")),
        )
    emit(
        "T1 cache options: M6c (SQLite models) and M6c-o (objects) `t1`, cache cold, 10 changed shards (s)",
        sel("T1", ["cache options"]),
    )
    for lib in LIBS:
        emit(
            f"T1 including validation (information): M1b `t1`, cache warm, `{lib}` (s)",
            sel("T1", ["information (M1b)"], lambda sp, lib=lib: sp.name.endswith(f"`{lib}`")),
        )
    emit(
        "T2 memory after load: (a) M2 `rss` (`cpython-pp`: PSS peak), (c) M6d `rss` warm (GiB)",
        sel("T2", ["(a)", "(c)"]),
    )
    for q in SQL:
        emit(
            f"T2 (b) hybrid with `{q}`: M2 value of (a) + M6 `rss_delta` (GiB, approximation)",
            sel("T2", ["(b)"], lambda sp, q=q: sp.name.endswith(f"+{q}`")),
        )
    emit(
        "T3 single write, p99, without fsync (ms): (a) max over `kind` of M3 `write_p99`; (b) of M3 `write_p99` + "
        "M6w `row_update_p99`; (c) of M6w `total_p99`",
        sel("T3", ["(a)", "(b)", "(c)"]),
    )
    emit(
        "T4 neighbour query, p99 (ms): (a) M5, (b) the faster of M5 and M6, (c) M6; `query` neighbours",
        sel("T4", ["(a)", "(b)", "(c)"]),
    )
    emit(
        "T5 2-hop query, p99 (ms): (a) M5, (b) the faster of M5 and M6, (c) M6; `query` hop2",
        sel("T5", ["(a)", "(b)", "(c)"]),
    )
    emit(
        "T6 change check before a read: M4 part (s) `stat_sweep_p99`, `cpython-st` (ms; all D2 models)",
        sel("T6", ["all"]),
    )
    return out


def tally(all_specs: list[Spec]) -> dict[Spec, dict[str, Any]]:
    """Per spec: counts per (size, width) and per size, and the worst value / limit per size."""
    res: dict[Spec, dict[str, Any]] = {}
    for sp in all_specs:
        per: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
        size_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        worst: dict[str, tuple[float, float]] = {}
        for row in judged_rows(sp.both):
            v = Verdict(sp, row)
            if not v.applies:
                continue
            w = "both" if sp.both else str(row[3])
            per[(row[1], w)][v.word] += 1
            size_counts[row[1]][v.word] += 1
            if v.ratio is not None and v.value is not None and (row[1] not in worst or v.ratio > worst[row[1]][0]):
                worst[row[1]] = (v.ratio, v.value)
        res[sp] = {"per": per, "size": size_counts, "worst": worst}
    return res


def section_summary(all_specs: list[Spec], tal: dict[Spec, dict[str, Any]]) -> list[str]:
    """Section 5: verdict counts per spec, size and width."""
    n = len(HOST_RUNS)
    out = [
        "## 5. Verdict summary",
        "",
        (
            f"Counts over the cells of section 4 per size and shard width ({n} host runs x 3 ratios = {3 * n} cells "
            f"each; `cpython-st-slots` and its composites: {n} cells per size at width 3, ratio 5; "
            "T4 and T5 have one row for both widths, because width 3 stands for both). "
            "Worst = the highest value / limit of the column and size, "
            "with its value in brackets (T1 s, T2 GiB, T3 to T6 ms)."
        ),
        "",
    ]
    rows_out = []
    for sp in all_specs:
        t = tal[sp]
        cells = [sp.t, sp.model, sp.name]
        for size in JUDGED:
            if sp.both:
                cells += ["(as width 3)", counts_text(t["per"][(size, "both")])]
            else:
                cells += [counts_text(t["per"][(size, "2")]), counts_text(t["per"][(size, "3")])]
            w = t["worst"].get(size)
            cells.append(f"{w[0]:.2f} ({num(w[1])})" if w else "n/a")
        rows_out.append(cells)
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
        rows_out,
        ["l", "l", "l", "l", "l", "r", "l", "l", "r"],
    )
    out.append("")
    return out


def summary_table(all_specs: list[Spec], tal: dict[Spec, dict[str, Any]]) -> tuple[list[str], dict[str, int]]:
    """The headline table: counts per threshold and model, per size."""
    keys: list[tuple[str, str]] = []
    for sp in all_specs:
        if (sp.t, sp.model) not in keys:
            keys.append((sp.t, sp.model))
    grand: dict[str, int] = defaultdict(int)
    out_rows = []
    for t, model in keys:
        group = [sp for sp in all_specs if (sp.t, sp.model) == (t, model)]
        per_size: dict[str, dict[str, int]] = {s: defaultdict(int) for s in JUDGED}
        for sp in group:
            for size in JUDGED:
                for w, c in tal[sp]["size"][size].items():
                    per_size[size][w] += c
                    if model != "information (M1b)":
                        grand[w] += c
        label = model + (" hybrid (approximation)" if model == "(b)" else "")
        names = [sp.name for sp in group]
        out_rows.append([t, label, ", ".join(names), counts_text(per_size["s1m"]), counts_text(per_size["s12m"])])
    return table(["Threshold", "Model", "Variants", "s1m", "s12m"], out_rows, ["l", "l", "l", "l", "l"]), grand


# -- context sections --------------------------------------------------------------------------------------------


def section_sources(d: Data, envs: dict[str, dict[str, Any]]) -> list[str]:
    """Section 1: sources, runtime settings, versions and completeness."""
    commits = sorted({r["params"]["bench_commit"] for r in d.records})
    overrides = sorted({json.dumps(r["params"]["override"]) for r in d.records})
    out = [
        "## 1. Sources, runtime and completeness",
        "",
        (
            f"Records: the result files `results/python/<host-run>/*.jsonl` (RM 12.1), {group(d.total)} records in "
            f"{sum(len(v) for v in d.files.values())} files, {group(d.superseded)} superseded by newer batches. "
            f"`bench_commit`: {code(c[:12] for c in commits)}; `override`: {', '.join(f'`{o}`' for o in overrides)}."
        ),
        "",
        "Records per status and host run:",
        "",
    ]
    rows_out = []
    for hr in HOST_RUNS:
        st: dict[str, int] = defaultdict(int)
        for name in d.files[hr]:
            for r in d.batches.get((hr, name), []):
                st[r["status"]] += 1
        rows_out.append(
            [hr, str(len(d.files[hr]))]
            + [group(st[k]) for k in ["ok", "stopped", "skipped", "failed"]]
            + [group(sum(st.values()))]
        )
    out += table(["Host run", "Files", "ok", "stopped", "skipped", "failed", "Total"], rows_out) + [""]
    extra = sum(
        1
        for r in d.records
        if r["measurement"] == "M6d" and r["metric"] == "file_size" and r["params"]["cache"] == "cold"
    )
    out += [
        (
            "Completeness (ACC-002, ACC-008): `spike/perf/python/batches/check_matrix.py results "
            "spike/perf/results/python` expands the `python` rows of RM 13 and checks every cell and the `params` "
            "values; `scripts/check_results.py spike/perf/results/python` checks schema and vocabulary. Both ran on "
            "this data before the report (plan, Task 160.100) and are not repeated by this script. Beyond the RM 13 "
            f"cells, M6d `sqlite-file` writes `file_size` also with cache cold ({group(extra)} `ok` records, plan "
            "decision of Phase 145); they are not judged."
        ),
        "",
        "Runtime settings per host run, read from the records (`params.runtime`, `params.threads`, `params.workers`):",
        "",
    ]
    rows_out = []
    for hr in HOST_RUNS:
        recs = [r for r in d.records if r["host_run"] == hr and r["params"]["runtime"]]
        gil = sorted({r["params"]["runtime"]["version"] for r in recs if not r["params"]["runtime"]["free_threaded"]})
        ft = sorted({r["params"]["runtime"]["version"] for r in recs if r["params"]["runtime"]["free_threaded"]})
        ft_gil = sorted(
            {
                str(r["params"]["runtime"]["gil_enabled"]).lower()
                for r in recs
                if r["params"]["runtime"]["free_threaded"]
            }
        )
        thr = sorted({str(r["params"]["runtime"]["gc_threshold"]) for r in recs})
        pp = sorted({(r["params"]["threads"], r["params"]["workers"]) for r in recs if r["variant"] == "cpython-pp"})
        tp = sorted({(r["params"]["threads"], r["params"]["workers"]) for r in recs if r["variant"] == "cpython-ft-tp"})
        sm = sorted({str(r["params"]["runtime"]["start_method"]) for r in recs if r["variant"] == "cpython-pp"})
        gcs = sorted({r["params"]["runtime"]["gc_policy"] for r in recs})
        rows_out.append(
            [
                hr,
                ", ".join(gil),
                ", ".join(ft) + f" (GIL {', '.join(ft_gil)})",
                ", ".join(thr),
                ", ".join(f"{t} / {w}" for t, w in pp),
                ", ".join(f"{t} / {w}" for t, w in tp),
                ", ".join(sm),
                ", ".join(f"`{g}`" for g in gcs),
            ]
        )
    out += table(
        [
            "Host run",
            "CPython (GIL)",
            "CPython (free-threaded)",
            "`gc_threshold`",
            "`cpython-pp` threads / workers",
            "`cpython-ft-tp` threads / workers",
            "`start_method` `cpython-pp`",
            "`gc_policy`",
        ],
        rows_out,
        ["l"] * 8,
    )
    sqlite = sorted({r["params"]["sqlite_version"] for r in d.records if r["params"]["sqlite_version"]})
    pk = []
    for pkg in ["orjson", "xxhash", "jsonschema", "fastjsonschema", "jsonschema-rs", "watchdog", "inotify-simple"]:
        gil_v = sorted({envs[h]["tools"]["cpython"]["packages"].get(pkg, "not installed") for h in HOSTS})
        ft_v = sorted({envs[h]["tools"]["cpython_ft"]["packages"].get(pkg, "not installed") for h in HOSTS})
        pk.append(f"{pkg} {', '.join(gil_v)} / {', '.join(ft_v)}")
    lock = sorted({envs[h]["lock_files_sha256"]["python/uv.lock"][:16] for h in HOSTS})
    out += [
        "",
        (
            "Other variants (`threads` / `workers`): "
            + "; ".join(
                f"`{v}` {', '.join(f'{t} / {w}' for t, w in thread_sets(d, v))}"
                for v in [
                    "cpython-st",
                    "cpython-ft-st",
                    "cpython-st-json",
                    "cpython-st-slots",
                    "sqlite-mem",
                    "sqlite-file",
                ]
            )
            + "; `start_method` outside `cpython-pp`: "
            + ", ".join(
                sorted({str(r["params"]["runtime"]["start_method"]) for r in d.records if r["variant"] != "cpython-pp"})
            )
            + "; `params.gc` in all records: "
            + ", ".join(f"`{g}`" for g in sorted({r["params"]["gc"] for r in d.records}))
            + "."
        ),
        "",
        (
            f"Packages (`python/uv.lock`, SHA-256 {code(x + '...' for x in lock)} on every host, GIL build / "
            f"free-threaded build, `results/env/<host>.json`): {'; '.join(pk)}. SQLite in the records "
            f"(`params.sqlite_version`): {', '.join(sqlite)}."
        ),
        "",
    ]
    hosts = []
    for h in HOSTS:
        m = envs[h]["machine"]
        hosts.append(
            f"{h} {m['cpu']['model']}, {m['cpu']['logical_cpus']} logical CPUs, {m['mem_total_kib'] / 2**20:.0f} GiB, "
            f"{m['libc']}, virtualization {m['virtualization']['systemd_detect_virt']}"
        )
    shared = " `nxt` and `nxt-w8` run on nxt (`nxt-w8`: pools of 8)." if {"nxt", "nxt-w8"} <= set(HOST_RUNS) else ""
    out += [
        f"Hosts (`results/env/<host>.json`): {'; '.join(hosts)}.{shared}",
        "",
    ]
    return out


def parallelism(d: Data) -> dict[str, int]:
    """``P`` per host run: the largest ``threads`` or ``workers`` of its records (REQ-002)."""
    return {
        hr: max(max(r["params"]["threads"], r["params"]["workers"]) for r in d.records if r["host_run"] == hr)
        for hr in HOST_RUNS
    }


def vm_hosts(envs: dict[str, dict[str, Any]]) -> list[str]:
    """The hosts that are virtual machines (``systemd-detect-virt``)."""
    return [h for h in HOSTS if envs[h]["machine"]["virtualization"]["systemd_detect_virt"] != "none"]


def word(n: int) -> str:
    """Small counts as words ("four host runs")."""
    return NUMBER_WORDS.get(n, str(n))


def thread_sets(d: Data, variant: str) -> list[tuple[int, int]]:
    """The distinct (threads, workers) pairs of a variant's records."""
    return sorted({(r["params"]["threads"], r["params"]["workers"]) for r in d.records if r["variant"] == variant})


def batch_span(name: str, recs: list[dict[str, Any]]) -> float:
    """Hours from the batch start (file name) to the last record of the batch."""
    start = datetime.datetime.strptime(name[:16], "%Y%m%dT%H%M%SZ").replace(tzinfo=datetime.UTC)
    last = max(
        datetime.datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.UTC) for r in recs
    )
    return (last - start).total_seconds() / 3600


def runtime_totals(d: Data) -> dict[str, dict[str, float]]:
    """Per host run: summed batch spans of M1b and of the rest (hours)."""
    res: dict[str, dict[str, float]] = {hr: {"m1b": 0.0, "rest": 0.0} for hr in HOST_RUNS}
    for (hr, name), recs in d.batches.items():
        res[hr]["m1b" if "-py-m1b-" in name else "rest"] += batch_span(name, recs)
    return res


def section_runs(d: Data) -> list[str]:
    """Section 2: batches, spans, machine load; measured against projected runtime."""
    commits: dict[str, list[str]] = defaultdict(list)
    for hr in HOST_RUNS:
        for c in sorted({r["params"]["bench_commit"][:7] for r in d.records if r["host_run"] == hr}):
            commits[c].append(hr)
    first, *later = commits
    out = [
        "## 2. Runs",
        "",
        (
            f"One batch per label (plan, decision 8), run batch by batch through `remote_run.py run --commit {first}`"
            + "".join(f" (host run{'s' if len(commits[c]) > 1 else ''} {code(commits[c])}: `{c}`)" for c in later)
            + " per TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0. Span = batch start (from the file name) to the last "
            "record of the batch, so it includes the launcher's preparation, eviction and pre-reads but not the copy "
            "back. `load1` = `params.machine_load.load1` before the jobs (RM 9.1), minimum to maximum over the jobs."
        ),
        "",
    ]
    rows_out = []
    for hr in HOST_RUNS:
        for name in d.files[hr]:
            recs = d.batches.get((hr, name), [])
            if not recs:
                continue
            jobs: dict[str, float] = {r["params"]["job_id"]: r["params"]["machine_load"]["load1"] for r in recs}
            rows_out.append(
                [
                    hr,
                    f"`{name}`",
                    group(len(jobs)),
                    group(len(recs)),
                    f"{batch_span(name, recs):.2f}",
                    f"{min(jobs.values()):.2f} to {max(jobs.values()):.2f}",
                ]
            )
    out += table(
        ["Host run", "Batch file", "Jobs", "Records", "Span h", "`load1` before the jobs"],
        rows_out,
        ["l", "l", "r", "r", "r", "r"],
    )
    tot = runtime_totals(d)
    out += [
        "",
        (
            f"Measured against projected runtime (RM 15; quick summaries (a) and (b) of the plan, ACC-010). RM 15 "
            f"estimated {RM15_TOTAL_H} h per Python host run (M1b {RM15_M1B_H} h, worst case of M1b {RM15_WORST_H} "
            "h). Summary (a) projected each host run from the s10k smoke and the probes (linear in entities from s1m "
            "to s12m; a margin of about 1.5 times stated separately); summary (b) scaled (a) with the group factors of "
            "the first complete host run `jsys0`. Wall clock = first submission to the last fetch of the host run, "
            "from the plan (it includes the copy back and the gaps between batches)."
            + (
                " For `dgx2` (plan of FEAT feat-5-spike-dgx2, Task 180.130) summary (a) is the same linear "
                "projection, and the column (b) shows its projection scaled per batch with the measured / projected "
                "factors of `nxt`, `jsys0` and `jsys1` (mean, range in brackets)."
                if "dgx2" in HOST_RUNS
                else ""
            )
        ),
        "",
    ]
    rows_out = []
    for hr in HOST_RUNS:
        m1b, rest = tot[hr]["m1b"], tot[hr]["rest"]
        pa = PROJ_A.get(hr)
        rows_out.append(
            [
                hr,
                f"{m1b:.1f}",
                f"{rest:.1f}",
                f"{m1b + rest:.1f}",
                f"{WALL_H[hr]:.1f}" if hr in WALL_H else "n/a",
                f"{pa[0]:.1f} / {pa[1]:.1f} / {pa[2]:.1f}" if pa else "n/a",
                f"{(m1b + rest) / pa[2]:.2f}" if pa else "n/a",
                PROJ_B.get(hr, "n/a"),
                RM15_TOTAL_H,
            ]
        )
    out += table(
        [
            "Host run",
            "M1b span h",
            "Rest span h",
            "Total span h",
            "Wall clock h",
            "Summary (a) M1b / rest / total h",
            "Span / (a)",
            "Summary (b) total h",
            "RM 15 h",
        ],
        rows_out,
        ["l", "r", "r", "r", "r", "r", "r", "l", "l"],
    )
    grand = sum(t["m1b"] + t["rest"] for t in tot.values())
    wall = sum(WALL_H[hr] for hr in HOST_RUNS if hr in WALL_H)
    stopped = sum(1 for r in d.records if r["status"] == "stopped")
    out += [
        "",
        (
            f"Together {grand:.1f} h of batch spans ({wall:.1f} h wall clock) for {word(len(HOST_RUNS))} host runs, "
            f"against about {RM15_PER_RUN_H[0] * len(HOST_RUNS)} to {RM15_PER_RUN_H[1] * len(HOST_RUNS)} h by RM 15. "
            f"`stopped` records (time cap or memory): {stopped}"
            + (", so the M1b worst case of RM 15 did not occur." if stopped == 0 else ".")
        ),
        "",
    ]
    return out


def cs_write_tail(d: Data) -> str:
    """The C# ``st`` M3 tail at s12m r3 c2 without fsync, from ``results/csharp`` (newest batch per file order)."""
    base = RESULTS / "csharp"
    per_hr: dict[str, list[float]] = {}
    for hr in HOST_RUNS:
        cells: dict[str, list[float]] = {}
        for path in sorted((base / hr).glob("*.jsonl")) if (base / hr).is_dir() else []:
            found: dict[str, list[float]] = defaultdict(list)
            for line in path.read_text(encoding="utf-8").splitlines():
                if '"M3"' not in line:
                    continue
                r = json.loads(line)
                p = r["params"]
                if (
                    r["measurement"] == "M3"
                    and r["variant"] == "st"
                    and r["size"] == "s12m"
                    and r["ratio"] == 3
                    and r["shard_chars"] == 2
                    and r["metric"] == "write_p99"
                    and p["fsync"] is False
                    and r["status"] == "ok"
                ):
                    found[p["kind"]].append(float(r["value"]))
            if found:
                cells = dict(found)  # a newer batch replaces the configuration (RM 12.1)
        if cells:
            per_hr[hr] = [x for k in KINDS for x in cells.get(k, [])]
    src = "`results/csharp/<host-run>/*-cs-write.jsonl`, FEAT feat-1-spike-cs"
    if not per_hr:
        return f"C# `st` also shows a tail at width 2 (s12m, r3, c2, without fsync; source: {src})"
    py = {
        hr: [
            x
            for k in KINDS
            for x in d.vals((hr, "s12m", 3, 2), "M3", "cpython-st", "none", "write_p99", fsync=False, kind=k)
        ]
        for hr in HOST_RUNS
    }
    return (
        "C# `st` also shows a tail at width 2, larger than Python's on some host runs: s12m r3 c2 without fsync, "
        "`write_p99` of the single runs, node and edge (ms), C# `st` against `cpython-st`: "
        + "; ".join(f"`{hr}` {rng(v)} against {rng(py[hr])}" for hr, v in per_hr.items())
        + f" (source: {src})"
    )


def cs_m6_p99(hr: str, row: Row, query: str) -> list[float]:
    """C# M6 `query_p99` of one cell over both SQLite variants and all runs (``results/csharp``, newest batch)."""
    found: dict[str, list[float]] = {}
    for path in sorted((RESULTS / "csharp" / hr).glob("*.jsonl")) if (RESULTS / "csharp" / hr).is_dir() else []:
        per: dict[str, list[float]] = defaultdict(list)
        for line in path.read_text(encoding="utf-8").splitlines():
            if '"M6"' not in line or f'"{query}"' not in line:
                continue
            r = json.loads(line)
            if (
                (r["measurement"], r["size"], r["ratio"], r["shard_chars"], r["metric"])
                == ("M6", row[1], row[2], row[3], "query_p99")
                and r["params"]["query"] == query
                and r["status"] == "ok"
            ):
                per[r["variant"]].append(float(r["value"]))
        found.update(per)  # a newer batch replaces the configuration (RM 12.1)
    return [x for xs in found.values() for x in xs]


# Section "Host run `dgx2`": a neighbours tail of Python at s12m-r10-c3 is counted where the median `query_p99` is more
# than TAIL_FACTOR times the median `query_p95` of the same cell (both variants); at s12m-r5-c3 the factor is at most
# about 43 on every host run, at s12m-r10-c3 above 500.
TAIL_FACTOR = 100.0


def dgx2_findings(d: Data, refs: dict[str, str]) -> list[str]:
    """Findings of the host run `dgx2` (aarch64, FEAT feat-5-spike-dgx2), computed from the records."""
    hr0 = "dgx2"
    others = [hr for hr in HOST_RUNS if hr != hr0]
    ref = "nxt" if "nxt" in HOST_RUNS else others[0]
    s = 1000.0

    def cm(hr: str, row: tuple[str, int, int], meas: str, var: str, lib: str, metric: str, **kw: Any) -> float | None:
        return d.cell_median((hr, *row), meas, var, lib, metric, **kw)

    cell = ("s12m", 5, 3)
    items = [
        ("M1 `cpython-st` warm `t1` (s)", "M1", "cpython-st", "none", "t1", s, {"cache": "warm"}),
        ("M1 `cpython-st-json` warm `t1` (s)", "M1", "cpython-st-json", "none", "t1", s, {"cache": "warm"}),
        ("M1 `cpython-ft-st` warm `t1` (s)", "M1", "cpython-ft-st", "none", "t1", s, {"cache": "warm"}),
        ("M1b `cpython-st` `jsonschema` `t1` (s)", "M1b", "cpython-st", "jsonschema", "t1", s, {"cache": "warm"}),
        ("M1b `cpython-ft-st` `jsonschema` `t1` (s)", "M1b", "cpython-ft-st", "jsonschema", "t1", s, {"cache": "warm"}),
        ("M1b `cpython-ft-tp` `jsonschema` `t1` (s)", "M1b", "cpython-ft-tp", "jsonschema", "t1", s, {"cache": "warm"}),
        ("M1b `cpython-pp` `jsonschema` `t1` (s)", "M1b", "cpython-pp", "jsonschema", "t1", s, {"cache": "warm"}),
        ("M1b `cpython-st` `jsonschema-rs` `t1` (s)", "M1b", "cpython-st", "jsonschema-rs", "t1", s, {"cache": "warm"}),
        ("M2 `cpython-ft-tp` `rss` (GiB)", "M2", "cpython-ft-tp", "none", "rss", GIB, {"cache": "warm"}),
        ("M4 `cpython-st` `stat_sweep_p50` (ms)", "M4", "cpython-st", "none", "stat_sweep_p50", 1.0, {}),
        ("M6d `sqlite-file` cold `t1` (s)", "M6d", "sqlite-file", "none", "t1", s, {"cache": "cold"}),
        (
            "M6c `sqlite-file` cold, 1 change, `t1` (s)",
            "M6c",
            "sqlite-file",
            "none",
            "t1",
            s,
            {"cache": "cold", "changes": 1},
        ),
    ]
    rows_out = []
    val: dict[str, dict[str, float | None]] = {}
    for label, meas, var, lib, metric, scale, kw in items:
        val[label] = {hr: div(cm(hr, cell, meas, var, lib, metric, **kw), scale) for hr in HOST_RUNS}
        f = div(val[label][hr0], val[label][ref])
        rows_out.append(
            [label] + [num_or_na(val[label][hr]) for hr in HOST_RUNS] + [f"{f:.2f}" if f is not None else "n/a"]
        )
    out = [
        (
            "dgx2 is the only aarch64 host (`results/env/dgx2.json`); the host run `dgx2` uses all logical CPUs "
            "without pinning (FEAT feat-5-spike-dgx2, REQ-001), and its measured modules equal those of "
            "FEAT feat-2-spike-py (REQ-012). Medians at s12m-r5-c3 per host run, and `dgx2` / "
            f"`{ref}`:"
        ),
        "",
    ]
    out += table(
        ["Cell"] + [f"`{hr}`" for hr in HOST_RUNS] + [f"`dgx2` / `{ref}`"],
        rows_out,
        ["l"] + ["r"] * (len(HOST_RUNS) + 1),
    )
    st, ft, js = (val[k] for k in [items[0][0], items[2][0], items[1][0]])
    ft_st = {hr: div(ft[hr], st[hr]) for hr in HOST_RUNS}
    ft_js = {hr: div(ft[hr], js[hr]) for hr in HOST_RUNS}
    known = [hr for hr in HOST_RUNS if ft_st[hr] is not None]
    top = max(known, key=lambda hr: ft_st[hr] or 0.0) if known else None
    tp, fst = val[items[5][0]], val[items[4][0]]
    sp = {hr: div(fst[hr], tp[hr]) for hr in HOST_RUNS}
    m2_all = [
        div(cm(hr0, cell, "M2", v, "none", "rss", cache="warm"), cm(hr, cell, "M2", v, "none", "rss", cache="warm"))
        for v in M1_VARIANTS
        for hr in others
    ]
    m2 = [abs(x - 1) for x in m2_all if x is not None]
    py_tail = {
        hr: cm(hr, ("s1m", 5, 3), "M6", "sqlite-mem", "none", "query_p99", query="neighbours") for hr in HOST_RUNS
    }
    py_tail_f = {
        hr: cm(hr, ("s1m", 5, 3), "M6", "sqlite-file", "none", "query_p99", query="neighbours") for hr in HOST_RUNS
    }
    cs_tail = {hr: cs_m6_p99(hr, (hr, "s1m", 5, 3), "neighbours") for hr in HOST_RUNS}
    cs_hi = [hr for hr in HOST_RUNS if cs_tail[hr] and statistics.median(cs_tail[hr]) > 1.0]
    r10 = {
        q: {hr: cm(hr, ("s12m", 10, 3), "M6", q, "none", "query_p99", query="neighbours") for hr in HOST_RUNS}
        for q in SQL
    }
    r10_95 = {
        q: {hr: cm(hr, ("s12m", 10, 3), "M6", q, "none", "query_p95", query="neighbours") for hr in HOST_RUNS}
        for q in SQL
    }
    tail_f = {q: {hr: div(r10[q][hr], r10_95[q][hr]) for hr in HOST_RUNS} for q in SQL}
    known_f = [hr for hr in HOST_RUNS if all(tail_f[q][hr] is not None for q in SQL)]
    with_tail = [hr for hr in known_f if all((tail_f[q][hr] or 0.0) > TAIL_FACTOR for q in SQL)]
    tail_where = (
        "every host run"
        if with_tail and with_tail == known_f == HOST_RUNS
        else (code(with_tail) if with_tail else "no host run")
    )
    out += [
        "",
        (
            "Free-threaded build: M1 `cpython-ft-st` / `cpython-st` warm `t1` is "
            + ", ".join(f"`{hr}` {ft_st[hr]:.2f}" for hr in known)
            + (f", highest on `{top}`" if top else "")
            + "; `cpython-ft-st` / `cpython-st-json` (the same stdlib parser) is "
            + ", ".join(f"`{hr}` {ft_js[hr]:.2f}" for hr in HOST_RUNS if ft_js[hr] is not None)
            + ". M1b `jsonschema`: the thread pool `cpython-ft-tp` gains "
            + ", ".join(f"`{hr}` {sp[hr]:.2f}" for hr in HOST_RUNS if sp[hr] is not None)
            + f" times over `cpython-ft-st` (section {refs['m1b']}). Memory: M2 `rss` of every variant on `dgx2` "
            + (f"differs from the other host runs by at most {100 * max(m2):.1f} %." if m2 else "differs by n/a.")
        ),
        "",
        (
            "M6 neighbours `query_p99` at s1m-r5-c3 (ms, `sqlite-mem` / `sqlite-file`): "
            + ", ".join(f"`{hr}` {num_or_na(py_tail[hr])} / {num_or_na(py_tail_f[hr])}" for hr in HOST_RUNS)
            + (
                f". C# has a tail of {rng(x for hr in cs_hi for x in cs_tail[hr])} ms in this cell on "
                f"{code(cs_hi)} (`results/csharp/<host-run>/`, FEAT feat-1-spike-cs and FEAT feat-5-spike-dgx2); "
                "Python does not, so that tail is specific to the C# build"
                if cs_hi
                else ""
            )
            + ". Python's own neighbours tail at s12m-r10-c3 (`sqlite-mem` "
            + rng(r10["sqlite-mem"].values())
            + " ms, `sqlite-file` "
            + rng(r10["sqlite-file"].values())
            + f" ms over the host runs; `dgx2` {num_or_na(r10['sqlite-mem'][hr0])} / "
            f"{num_or_na(r10['sqlite-file'][hr0])}): there the median `query_p99` is "
            + rng(f for q in SQL for f in tail_f[q].values())
            + f" times the median `query_p95` (`dgx2` {num_or_na(tail_f['sqlite-mem'][hr0])} / "
            f"{num_or_na(tail_f['sqlite-file'][hr0])}), more than {TAIL_FACTOR:.0f} times in both variants on "
            f"{tail_where}."
        ),
        "",
    ]
    return out


def section_findings(d: Data, envs: dict[str, dict[str, Any]], refs: dict[str, str]) -> list[str]:
    """Section 6: findings and anomalies, computed from the records."""
    s = 1000.0
    out = ["## 6. Findings and anomalies", ""]
    n = 1

    def head(title: str, key: str | None = None) -> None:
        nonlocal n
        out.extend([f"### 6.{n} {title}", ""])
        if key:
            refs[key] = f"6.{n}"
        n += 1

    def over(hr: str, size: str, meas: str, var: str, lib: str, metric: str, **series: Any) -> float | None:
        """Median over ratios and widths of the cell medians of one host run and size."""
        xs = [d.cell_median((hr, size, r, c), meas, var, lib, metric, **series) for r in RATIOS for c in WIDTHS]
        return med([x for x in xs if x is not None])

    # -- statuses and memory limits
    status: dict[str, int] = defaultdict(int)
    for r in d.records:
        status[r["status"]] += 1
    head("Stopped, failed and skipped records", "status")
    rows_out = []
    for hr in HOST_RUNS:
        recs = [r for r in d.records if r["host_run"] == hr]
        lims = [r["params"]["limit_bytes"] / GIB for r in recs]
        peak = max(recs, key=lambda r: r["params"]["peak_pss_bytes"] or 0)
        where = (
            f"{peak['measurement']} `{peak['variant']}` {peak['lib']} {peak['size']} "
            f"r{peak['ratio']} c{peak['shard_chars']}"
        )
        rows_out.append(
            [
                hr,
                f"{min(lims):.1f} to {max(lims):.1f}",
                f"{peak['params']['peak_pss_bytes'] / GIB:.1f}",
                f"{peak['params']['peak_pss_bytes'] / peak['params']['limit_bytes']:.2f}",
                where,
            ]
        )
    not_ok = len(d.records) - status.get("ok", 0)
    out += [
        (
            f"Counted records by status: {', '.join(f'{k} {group(v)}' for k, v in sorted(status.items()))}. "
            + (
                "No job was stopped by the time cap or the memory watchdog, none failed a correctness check (counts, "
                "byte identity, `old` checks, first-10-shards checks, visited counts, M6c and M6c-o checks after "
                "ready, fixture checks) or the launcher contract, and no rerun was needed (RM 9.7)."
                if not_ok == 0
                else f"{group(not_ok)} records are not `ok`; their cells show the status in sections 3 to 5."
            )
            + " The per-job memory limit (`params.limit_bytes`) and the highest tree PSS peak of each host run:"
        ),
        "",
    ]
    out += table(
        ["Host run", "Limit GiB (min to max)", "Highest PSS peak GiB", "Peak / limit", "In"],
        rows_out,
        ["l", "r", "r", "r", "l"],
    )
    out.append("")

    # -- memory per entity
    head("Memory per entity and the s12m PSS peaks")
    rows_out = []
    for v in M1_VARIANTS:
        cells = [f"`{v}`"]
        for size in JUDGED:
            for ratio in RATIOS:
                xs = [
                    d.cell_median((hr, size, ratio, c), "M2", v, "none", "rss", cache="warm")
                    for hr in HOST_RUNS
                    for c in WIDTHS
                ]
                xs2 = [x for x in xs if x is not None]
                cells.append(group(round(statistics.median(xs2) / ENTITIES[size])) if xs2 else "n/a")
        for size in JUDGED:
            rss = [
                d.cell_median((hr, size, r, c), "M2", v, "none", "rss", cache="warm")
                for hr in HOST_RUNS
                for r in RATIOS
                for c in WIDTHS
            ]
            peaks = [
                med(d.vals((hr, size, r, c), "M2", v, "none", "rss", "peak_pss_bytes", cache="warm"))
                for hr in HOST_RUNS
                for r in RATIOS
                for c in WIDTHS
            ]
            cells.append(rng(x / GIB for x in rss if x is not None))
            cells.append(rng(x / GIB for x in peaks if x is not None))
        rows_out.append(cells)
    out += [
        (
            "M2 `rss` per entity (bytes; median over host runs and widths of the cell medians), and per size the range "
            "over all cells of the M2 `rss` median and of the M1 warm job's tree PSS peak (`params.peak_pss_bytes` of "
            "the M2 `rss` record, GiB). Entities are the dicts as parsed (ids and timestamps as strings); "
            "`cpython-st-slots` uses `__slots__` classes and int ids. For `cpython-pp`, `rss` is the parent after the "
            "pool shut down, while its T2 value is the PSS peak, which includes the workers during the load."
        ),
        "",
    ]
    out += table(
        ["Variant"]
        + [f"{size} r{r} B/entity" for size in JUDGED for r in RATIOS]
        + [f"{size} {m} GiB" for size in JUDGED for m in ["`rss`", "PSS peak"]],
        rows_out,
    )
    peaks_by: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in d.records:
        if r["size"] != "s12m" or not r["params"]["peak_pss_bytes"]:
            continue
        k = (r["measurement"], r["variant"], r["lib"])
        if k not in peaks_by or r["params"]["peak_pss_bytes"] > peaks_by[k]["params"]["peak_pss_bytes"]:
            peaks_by[k] = r
    top = sorted(peaks_by.values(), key=lambda r: -r["params"]["peak_pss_bytes"])[:12]
    out += [
        "",
        "Highest tree PSS peaks at s12m over all host runs (one row per measurement, variant and library):",
        "",
    ]
    out += table(
        [
            "Measurement",
            "Variant",
            "`lib`",
            "PSS peak GiB",
            "Sampled RSS peak GiB",
            "Limit GiB",
            "Host run, ratio, width",
        ],
        [
            [
                r["measurement"],
                f"`{r['variant']}`",
                r["lib"],
                f"{r['params']['peak_pss_bytes'] / GIB:.1f}",
                f"{r['params']['peak_rss_bytes'] / GIB:.1f}",
                f"{r['params']['limit_bytes'] / GIB:.1f}",
                f"{r['host_run']}, r{r['ratio']}, c{r['shard_chars']}",
            ]
            for r in top
        ],
        ["l", "l", "l", "r", "r", "r", "l"],
    )
    out.append("")

    # -- stdlib json against orjson
    head("stdlib `json` against orjson, and the free-threaded build")

    def ratio_of(meas: str, metric: str, a: str, b: str, size: str, **series: Any) -> list[float]:
        xs = []
        for hr in HOST_RUNS:
            for r in RATIOS:
                for c in WIDTHS:
                    va = d.cell_median((hr, size, r, c), meas, a, "none", metric, **series)
                    vb = d.cell_median((hr, size, r, c), meas, b, "none", metric, **series)
                    if va and vb:
                        xs.append(va / vb)
        return xs

    rows_out = []
    for label, a, b in [
        ("`cpython-st-json` / `cpython-st` (parser)", "cpython-st-json", "cpython-st"),
        ("`cpython-ft-st` / `cpython-st-json` (build, same parser)", "cpython-ft-st", "cpython-st-json"),
        ("`cpython-ft-st` / `cpython-st` (both)", "cpython-ft-st", "cpython-st"),
    ]:
        cells = [label]
        for size in JUDGED:
            rr = ratio_of("M2", "rss", a, b, size, cache="warm")
            tt = ratio_of("M1", "t1", a, b, size, cache="warm")
            cells += [f"{statistics.median(x):.2f} ({rng(x)})" if x else "n/a" for x in (rr, tt)]
        rows_out.append(cells)
    out += [
        (
            "Ratios of the cell medians (median over host runs, ratios and widths; range in brackets). The parser "
            "alone (stdlib `json` instead of orjson on the GIL build) raises the memory after load by the first row; "
            "the free-threaded build with the same parser adds the second. orjson caches keys across calls, stdlib "
            "`json` memoizes keys only within one `loads` call (plan, Phase 110)."
        ),
        "",
    ]
    out += table(
        ["Ratio", "s1m M2 `rss`", "s1m M1 `t1` warm", "s12m M2 `rss`", "s12m M1 `t1` warm"],
        rows_out,
        ["l", "r", "r", "r", "r"],
    )
    out.append("")

    # -- M1b scaling
    head("`jsonschema` does not scale on the free-threaded thread pool", "m1b")
    rows_out = []
    par = {hr: max(r["params"]["threads"] for r in d.records if r["host_run"] == hr) for hr in HOST_RUNS}
    speed: dict[str, list[float]] = defaultdict(list)
    growth: dict[str, list[float]] = defaultdict(list)
    growth_hr: dict[str, list[float]] = defaultdict(list)
    slower: list[str] = []
    fastest: dict[str, set[str]] = defaultdict(set)
    for hr in HOST_RUNS:
        for lib in LIBS:
            t = {v: div(over(hr, "s12m", "M1b", v, lib, "t1", cache="warm"), s) for v in M1B_VARIANTS}
            v_fst = div(over(hr, "s12m", "M1b", "cpython-ft-st", lib, "validate_sum", cache="warm"), s)
            v_ftp = div(over(hr, "s12m", "M1b", "cpython-ft-tp", lib, "validate_sum", cache="warm"), s)
            sp, gr = div(t["cpython-ft-st"], t["cpython-ft-tp"]), div(v_ftp, v_fst)
            if sp is not None:
                speed[lib].append(sp)
                if sp < 1:
                    slower.append(f"`{hr}` `{lib}`")
            if gr is not None:
                growth[lib].append(gr)
                growth_hr[hr].append(gr)
            present = {v: x for v, x in t.items() if x is not None}
            if present:
                fastest[lib].add(min(present, key=lambda v: present[v]))
            rows_out.append(
                [hr, f"`{lib}`"]
                + [num_or_na(t[v]) for v in M1B_VARIANTS]
                + [
                    f"{sp:.2f}" if sp is not None else "n/a",
                    num_or_na(v_fst),
                    num_or_na(v_ftp),
                    f"{gr:.1f}" if gr is not None else "n/a",
                ]
            )
    out += [
        (
            "M1b at s12m, cache warm, median over ratios and widths of the cell medians (s). Speed-up = "
            "`cpython-ft-st` `t1` / `cpython-ft-tp` `t1` with `P` threads; growth = summed validation time of the "
            "thread pool / single-threaded. "
            + "; ".join(
                f"`{lib}`: speed-up {rng(speed[lib])}, growth {rng(growth[lib])}, "
                f"fastest variant {code(sorted(fastest[lib])) or 'n/a'}"
                for lib in LIBS
            )
            + ". The threads spend several to many times the single-threaded validation time, most with `jsonschema`, "
            "so the thread pool gains at most about 2 times over one thread; `cpython-ft-tp` is slower than "
            f"`cpython-ft-st` in: {', '.join(slower) if slower else 'none'}. Growth per host run (`P`; all three "
            "libraries): "
            + "; ".join(f"`{hr}` ({par[hr]}) {rng(growth_hr[hr])}" for hr in HOST_RUNS)
            + ". The process pool (`cpython-pp`) is the fastest M1b variant with every library."
        ),
        "",
    ]
    out += table(
        [
            "Host run",
            "`lib`",
            "`t1` `cpython-st`",
            "`t1` `cpython-pp`",
            "`t1` `cpython-ft-st`",
            "`t1` `cpython-ft-tp`",
            "Speed-up ft-tp",
            "`validate_sum` ft-st",
            "`validate_sum` ft-tp",
            "Growth",
        ],
        rows_out,
        ["l", "l", "r", "r", "r", "r", "r", "r", "r", "r"],
    )
    out.append("")

    # -- M4 (h) pool start-up
    head("`cpython-pp` M4 (h): the pool start-up dominates")
    rows_out = []
    start_up: list[float] = []
    share: list[float] = []
    for hr in HOST_RUNS:
        cells = [hr]
        for size in JUDGED:
            for cache in ["cold", "warm"]:
                a = over(hr, size, "M4", "cpython-pp", "none", "hash_sweep", cache=cache)
                b = over(hr, size, "M4", "cpython-ft-tp", "none", "hash_sweep", cache=cache)
                if a is None or b is None:
                    cells.append(f"{num_or_na(a)} / {num_or_na(b)} / n/a")
                    continue
                cells.append(f"{num(a)} / {num(b)} / {num(a - b)}")
                if size == "s1m" and cache == "warm":
                    start_up.append(a - b)
                    if a:
                        share.append((a - b) / a)
        rows_out.append(cells)
    out += [
        (
            "M4 (h) `hash_sweep` (ms), median over ratios and widths of the cell medians: `cpython-pp` / "
            "`cpython-ft-tp` / difference. The `cpython-pp` timing includes starting `P` `forkserver` processes "
            "(decision 11); the `cpython-ft-tp` timing includes starting `P` threads. At s1m with a warm cache the "
            f"difference, an estimate of the process-pool start-up, is {rng(start_up)} ms, that is "
            f"{rng(x * 100 for x in share)} % of the `cpython-pp` sweep."
        ),
        "",
    ]
    out += table(["Host run", "s1m cold", "s1m warm", "s12m cold", "s12m warm"], rows_out, ["l", "r", "r", "r", "r"])
    out.append("")

    # -- write tails
    head("Single writes at shard width 2: tail latencies", "tail")
    rows_out = []
    for size in JUDGED:
        for v in ST_VARIANTS:
            for c in WIDTHS:
                cells = [size, f"`{v}`", str(c)]
                for k in KINDS:
                    for metric in ["write_p50", "write_p99"]:
                        per_hr = []
                        for hr in HOST_RUNS:
                            xs = [
                                d.cell_median((hr, size, r, c), "M3", v, "none", metric, fsync=False, kind=k)
                                for r in RATIOS
                            ]
                            per_hr.append(med([x for x in xs if x is not None]))
                        cells.append(rng(per_hr))
                rows_out.append(cells)
    cs_tail = cs_write_tail(d)
    fs = {
        (f, k): d.cell_median(("nxt", "s1m", 3, 2), "M3", "cpython-st", "none", "write_p99", fsync=f, kind=k)
        for f in [False, True]
        for k in KINDS
    }
    fsync_cmp = (
        "`cpython-st` `nxt` s1m r3 c2 `write_p99` node / edge "
        + " / ".join(num(fs[(True, k)] or 0.0) for k in KINDS)
        + " ms with fsync against "
        + " / ".join(num(fs[(False, k)] or 0.0) for k in KINDS)
        + " ms without (medians over the runs)"
    )
    out += [
        (
            "M3 without fsync (ms): range over the host runs of the median over ratios of the cell medians. A write "
            "serializes the whole shard, so width 2 (256 shards per kind) writes about 16 times the bytes of width 3. "
            "At width 2 `cpython-st` (orjson) has the lower p50 but a long p99 tail, while `cpython-ft-st` (stdlib "
            "`json`) stays close to its p50; this tail decides T3 (a) and (b) of `cpython-st` at width 2 (section 5). "
            "The cause is not established; the finding stays open, without investigation or rerun (owner decision "
            "of 2026-12-18). Facts from the records: "
            + cs_tail
            + "; with fsync the tail is smaller although GC is on in both series: "
            + fsync_cmp
            + ". Candidates, none asserted: dirty-page writeback throttling, allocator or page-fault behaviour, "
            "Python GC."
        ),
        "",
    ]
    out += table(
        ["Size", "Variant", "Width", "node p50", "node p99", "edge p50", "edge p99"],
        rows_out,
        ["l", "l", "r", "r", "r", "r", "r"],
    )
    out.append("")

    # -- M4c
    head("M4c watcher latency: `watchdog` p99")
    rows_out = []
    per: dict[tuple[str, str, str], list[float]] = {}
    for lib in WATCHERS:
        for size in JUDGED:
            cells = [f"`{lib}`", size]
            for metric in ["notify_p50", "notify_p99", "notify_reload_p50", "notify_reload_p99"]:
                per_hr = [over(hr, size, "M4c", "cpython-st", lib, metric) or 0.0 for hr in HOST_RUNS]
                per[(lib, size, metric)] = per_hr
                cells.append(rng(per_hr))
            rows_out.append(cells)
    extra = [
        w - i
        for size in JUDGED
        for metric in ["notify_p50", "notify_p99"]
        for w, i in zip(per[("watchdog", size, metric)], per[("inotify-simple", size, metric)], strict=True)
    ]
    out += [
        (
            "Range over the host runs of the median over ratios and widths of the cell medians (ms). Over all host "
            f"runs and both sizes, `watchdog` (the production choice) is {rng(extra)} ms slower than the raw "
            "`inotify-simple` backend in `notify_p50` and `notify_p99`. `notify_reload` adds the M4b reload of the "
            f"shard; its p99 at s12m is {rng(per[('watchdog', 's12m', 'notify_reload_p99')])} ms with `watchdog` and "
            f"{rng(per[('inotify-simple', 's12m', 'notify_reload_p99')])} ms with `inotify-simple`."
        ),
        "",
    ]
    out += table(
        ["`lib`", "Size", "`notify_p50`", "`notify_p99`", "`notify_reload_p50`", "`notify_reload_p99`"],
        rows_out,
        ["l", "l", "r", "r", "r", "r"],
    )
    out.append("")

    # -- rss_delta
    head("`rss_delta` in M6", "rss_delta")
    rows_out = []
    uneven = []
    file_share: dict[str, list[float]] = defaultdict(list)
    s12m_file = [
        x
        for hr in HOST_RUNS
        for r in RATIOS
        for x in d.vals((hr, "s12m", r, 3), "M6", "sqlite-file", "none", "rss_delta")
    ]
    for q in SQL:
        for size in ["s100k", "s1m", "s12m"]:
            for ratio in RATIOS:
                deltas_all: list[float] = []
                per_hr = []
                for hr in HOST_RUNS:
                    xs = d.vals((hr, size, ratio, 3), "M6", q, "none", "rss_delta")
                    deltas_all += xs
                    per_hr.append(f"{statistics.median(xs) / MIB:.0f}" if xs else "n/a")
                fsz = d.cell_median((HOST_RUNS[0], size, ratio, 3), "M6", "sqlite-file", "none", "file_size")
                d6 = [d.cell_median((hr, size, ratio, 3), "M6d", q, "none", "rss", cache="warm") for hr in HOST_RUNS]
                sp = (max(deltas_all) - min(deltas_all)) / MIB if deltas_all else 0.0
                if sp >= 2:
                    uneven.append(f"`{q}` {size} r{ratio} ({sp:.0f} MiB)")
                if q == "sqlite-file" and fsz and deltas_all:
                    file_share[size].append(statistics.median(deltas_all) / fsz)
                rows_out.append(
                    [
                        f"`{q}`",
                        size,
                        str(ratio),
                        " / ".join(per_hr),
                        f"{sp:.0f}" if deltas_all else "n/a",
                        f"{fsz / MIB:.0f}" if fsz else "n/a",
                        rng(x / MIB for x in d6 if x is not None),
                    ]
                )
    out += [
        (
            "M6 `rss_delta` (MiB, width 3): the cell median per host run ("
            + " / ".join(f"`{hr}`" for hr in HOST_RUNS)
            + "), the spread (maximum minus minimum over all runs and host runs of the size and ratio), the "
            "`sqlite-file` `file_size` after the build, and M6d `rss` (warm; the whole process without an object "
            "store) for comparison. `rss_delta` repeats almost exactly over runs and host runs; spreads of 2 MiB or "
            "more: "
            + (", ".join(uneven) if uneven else "none")
            + f" (host libc: {', '.join(f'{h} {envs[h]["machine"]["libc"]}' for h in HOSTS)}). For `sqlite-mem` it "
            "grows with the database; for `sqlite-file` it is "
            + ", ".join(f"{rng(x * 100 for x in file_share[sz])} % at {sz}" for sz in file_share)
            + " of the file size. At s12m the `sqlite-file` `rss_delta` "
            + f"({rng(x / GIB for x in s12m_file)} GiB) is far "
            "above the 256 MiB `cache_size` of `sql/pragmas.sql`, so it likely includes heap retained after the build; "
            "the T2 (b) hybrid values are therefore an upper bound."
        ),
        "",
    ]
    out += table(
        ["Variant", "Size", "Ratio", "`rss_delta` per host run", "Spread", "`file_size` (`sqlite-file`)", "M6d `rss`"],
        rows_out,
        ["l", "l", "r", "r", "r", "r", "r"],
    )
    out.append("")

    # -- cold against warm
    head("Cold against warm loads per host run")
    rows_out = []
    cw: dict[str, list[float]] = defaultdict(list)
    for hr in HOST_RUNS:
        cells = [hr]
        for v, meas, metric in [
            ("cpython-st", "M1", "t1"),
            ("cpython-ft-tp", "M1", "t1"),
            ("sqlite-file", "M6d", "t1"),
            ("cpython-pp", "M4", "hash_sweep"),
        ]:
            cold = over(hr, "s12m", meas, v, "none", metric, cache="cold")
            warm = over(hr, "s12m", meas, v, "none", metric, cache="warm")
            f = div(cold, warm)
            if cold is None or warm is None or f is None:
                cells.append(f"{num_or_na(div(cold, s))} / {num_or_na(div(warm, s))} (n/a)")
                continue
            cw[hr].append(f)
            cells.append(f"{num(cold / s)} / {num(warm / s)} ({f:.2f})")
        rows_out.append(cells)
    shares = sorted({r["params"]["cached_share"] for r in d.records if r["params"]["cache"] == "cold"})
    out += [
        (
            "s12m, median over ratios and widths (s): cold / warm (cold / warm ratio). The launcher evicts the data "
            f"files before cold jobs (`cached_share` in the cold records: {', '.join(str(x) for x in shares)}). "
            "Cold / warm ratio per host run over these four columns: "
            + "; ".join(f"`{hr}` {rng(cw[hr])}" for hr in HOST_RUNS)
            + "".join(f". `{h}` is a VM with its data directory on a virtual disk (section 9)" for h in vm_hosts(envs))
            + "."
        ),
        "",
    ]
    out += table(
        ["Host run", "M1 `cpython-st`", "M1 `cpython-ft-tp`", "M6d `sqlite-file`", "M4 (h) `cpython-pp`"],
        rows_out,
        ["l", "r", "r", "r", "r"],
    )
    out.append("")

    # -- machine load
    head("Background load (R8) and the shared nxt", "load")
    rows_out = []
    for hr in HOST_RUNS:
        jobs: dict[str, float] = {}
        for r in d.records:
            p = r["params"]
            if r["host_run"] == hr and p["threads"] == 1 and p["workers"] == 0:
                jobs[p["job_id"]] = p["machine_load"]["load1"]
        xs = sorted(jobs.values())
        if not xs:
            rows_out.append([hr, "0", "n/a", "n/a", "n/a", "n/a"])
            continue
        rows_out.append(
            [
                hr,
                group(len(xs)),
                f"{xs[0]:.2f}",
                f"{statistics.median(xs):.2f}",
                f"{xs[min(len(xs) - 1, int(0.95 * len(xs)))]:.2f}",
                f"{xs[-1]:.2f}",
            ]
        )
    out += [
        (
            "`load1` before each single-threaded job (`threads` 1, `workers` 0; a parallel job raises the `load1` of "
            "the jobs after it, because `load1` lags). `jsys0` carries a steady load of other users (R8 of TSK "
            "f4c94fce-f68e-46e3-b7c6-896239a76ef0); the `nxt` and `nxt-w8` runs overlapped with the owner's own work "
            "on nxt (R6 overridden by the owner decision of 2026-12-15)."
        ),
        "",
    ]
    out += table(["Host run", "Jobs", "Minimum", "Median", "p95", "Maximum"], rows_out)
    out.append("")

    # -- runtime
    tot = runtime_totals(d)
    head("Measured against projected runtime")
    factors = [(tot[hr]["m1b"] + tot[hr]["rest"]) / PROJ_A[hr][2] for hr in HOST_RUNS if hr in PROJ_A]
    per_entity = [
        x / 1e6 * 1e3
        for hr in HOST_RUNS
        for r in RATIOS
        for c in WIDTHS
        for x in [d.cell_median((hr, "s1m", r, c), "M1", "cpython-st", "none", "t1", cache="warm")]
        if x is not None
    ]
    out += [
        (
            f"Section 2. The batch spans of the {word(len(HOST_RUNS))} host runs were "
            + ", ".join(f"`{hr}` {tot[hr]['m1b'] + tot[hr]['rest']:.1f} h" for hr in HOST_RUNS)
            + f", {rng(factors)} times the projection of summary (a), within its stated margin of about 1.5, and "
            f"about half of the RM 15 estimate ({RM15_TOTAL_H} h per host run). RM 15 assumed 7 to 11 microseconds "
            "per entity for a Python load; M1 `cpython-st` warm `t1` at s1m (process start included) is "
            f"{rng(per_entity)} microseconds per entity over all host runs, ratios and widths."
        ),
        "",
    ]
    if "dgx2" in HOST_RUNS:
        head("Host run `dgx2` (aarch64)", "dgx2")
        out += dgx2_findings(d, refs)
    return out


def section_hash(final: dict[str, Any], final4: dict[str, Any] | None, ds: dict[str, Any]) -> list[str]:
    """Section 7: cross-host hash checks."""
    rows_out = []
    checks = [
        ("FEAT feat-3-spike-base Phase 140, before the first full runs", ds["hash_check"]),
        ("This report (Task 160.100), after the Python host runs", final),
    ]
    if final4:
        checks.append(("This report, host run `dgx2` (FEAT feat-5-spike-dgx2, Task 190.100)", final4))
    for label, h in checks:
        rows_out.append(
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
        "## 7. Cross-host hash check (RM 2, RM 9.5)",
        "",
        (
            "`remote_run.py hashes --record spike/perf/results/python/hash-check-final.json` recomputed the XXH3-64 of "
            "every dataset file on each host under its per-host lock and compared the three hash files "
            "(`hash_check.py compare`). It proves that no job wrote into a dataset (RM 9.5). The check covers the "
            + (
                "three hosts of `versions.json` on the branch of FEAT feat-2-spike-py (nxt, jsys0, jsys1)."
                if final4
                else "three hosts of `versions.json` on this branch (nxt, jsys0, jsys1)."
            )
            + (
                " Before this report was regenerated with the host run `dgx2`, `remote_run.py hashes --record "
                "spike/perf/results/python/hash-check-final-dgx2.json` repeated the check over the "
                f"{word(len(final4['hosts']))} hosts of `versions.json` ({', '.join(final4['hosts'])}; FEAT "
                "feat-5-spike-dgx2, Task 190.100); the three-host record stays unchanged."
                if final4
                else ""
            )
            + " Sources: "
            "`results/shared/datasets.json` (`hash_check`)"
            + (", " if final4 else " and ")
            + "`results/python/hash-check-final.json` (its `comment` is the tool's default text)"
            + (" and `results/python/hash-check-final-dgx2.json`" if final4 else "")
            + "."
        ),
        "",
    ]
    out += table(
        ["Check", "Time (UTC)", "Commit", "Verdict", "Hosts", "Datasets", "Files", "Bytes", "Problems"],
        rows_out,
        ["l", "l", "l", "l", "l", "r", "r", "r", "r"],
    )
    out += [
        "",
        (
            f"Compute times: {', '.join(f'{h} {v} s' for h, v in final['compute_s'].items())}. The rewritten "
            "`results/shared/hashes/<host>.json` files are byte-identical to the committed ones (SHA-256 "
            f"`{str(final['hash_files_sha256'])[:16]}...` for all three)."
        ),
        "",
    ]
    if final4:
        same = final4["hash_files_sha256"] == final["hash_files_sha256"]
        out += [
            (
                f"Compute times of the check over {word(len(final4['hosts']))} hosts: "
                + ", ".join(f"{h} {v} s" for h, v in final4["compute_s"].items())
                + ". Its hash files are "
                + ("byte-identical to" if same else "DIFFERENT from")
                + f" those of the three-host check (SHA-256 `{str(final4['hash_files_sha256'])[:16]}...` for all "
                f"{word(len(final4['hosts']))}), so the datasets did not change during the runs of `dgx2`, and the "
                "datasets on dgx2 (generated there) are byte-identical to those of the x86 hosts."
            ),
            "",
        ]
    return out


def section_decisions() -> list[str]:
    """Section 8: owner decisions and readings that affect comparability with C# (plan, Decisions Made)."""
    return [
        "## 8. Decisions that affect comparability with C#",
        "",
        "From the plan's Decisions Made (owner decisions and readings confirmed by the owner):",
        "",
        (
            "- **SQLite inserts with `executemany`** (owner decision of 2026-12-13): rows are inserted through the "
            "shared prepared statements with one `executemany()` call per shard slice, split exactly at the "
            "100 000-row commit points, in M6, M6d, the M6w setup, `prep-cache`, M6c and M6c-o (M6c's reconcile: one "
            "call per changed shard). Statements, PRAGMAs, insert order, transactions and indexes are those of `sql/`; "
            "the tables are row-for-row identical to the per-row `execute` of `scripts/check_sql.py`, but the binding "
            "loop runs in C."
        ),
        (
            "- **M6w `old` check in the shard file** (owner decision of 2026-12-14): the untimed `old` check reads the "
            'entity\'s line in the run copy\'s shard file (`"updated":"<old>"`), not a `SELECT`; M6w executes only '
            "the statements of `sql/`, so `row_update` is not pre-warmed by a check query."
        ),
        (
            "- **GC policy** (decision 10, RM 11): `gc.disable()` during every load; `gc.collect()` and `gc.freeze()` "
            "after ready, outside the timings (`post_load_gc`), then `gc.enable()`; GC is on during all measured "
            "operations (M3, M4, M4b, M4c, M5, M6 queries, M6w). M1b (owner decision of 2026-12-13): GC is on while a "
            "shard is validated and off while it is parsed and while the indexes are built, in the single-threaded "
            "variants and in the `cpython-pp` workers. `cpython-ft-tp` (owner-confirmed reading): GC is process-wide, "
            "so it is on for the whole thread-pool stage (parse and validate) and off for the index phase. C# uses the "
            ".NET GC (workstation or server) without such a policy."
        ),
        (
            "- **Validators per thread** (owner-confirmed reading of 2026-12-13): in `cpython-ft-tp` each pool thread "
            "prepares its own validators (one set per thread, like one per process in `cpython-pp`)."
        ),
        (
            "- **Scope of `schema_prepare`** (owner-confirmed reading of 2026-12-13): reading the 14 schema files of "
            "the library's copy and building one validator each, timed without the library import; `jsonschema` also "
            "runs `check_schema`, `fastjsonschema` compiles; the value is the maximum over all preparations of the job "
            "(parent and every worker or thread), inside `t1`. `convert_sum` is not written."
        ),
        (
            "- **Pool start-up inside the timings** (decision 11, RM 10): the `cpython-pp` parse phase of M1 and M1b "
            "and the M4 (h) `hash_sweep` include starting the `forkserver` pool; the `cpython-ft-tp` thread pool is "
            "also created inside the M4 (h) timing."
        ),
        (
            "- **What `t1` of M1b contains** (RM 10, 12.2): in every M1b variant `t1` also contains the parent's "
            "schema preparation and the fixture check. The fixture check runs after T0, so it is inside `t1`, "
            "although RM 10 "
            "calls it untimed; this is unavoidable in a single process and costs a few ms."
        ),
        (
            "- **Imports in the `cpython-pp` workers**: the workers import the validation library and the parser after "
            "the pool starts, so these imports fall inside `load_phase` and `t1` (the pool start is part of the parse "
            "phase, RM 10). The docstrings of `spike/perf/python/bench_m1b.py` (lines 15 and 182) say otherwise; they "
            "are knowingly left unchanged, because the benchmark code is frozen at `bench_commit` 080a05d."
        ),
        (
            "- **GC in the hybrid and SQLite-only T1 values**: the M6 `build` behind T1 (b) runs with GC on (it is a "
            "measured operation after the setup load), M6d behind T1 (c) with GC off (it is a load)."
        ),
        (
            "- **Parsers per build** (RM 3): orjson has no cp314t wheel, so the free-threaded variants parse and "
            "serialize with stdlib `json`; `cpython-st-json` separates the parser effect from the build effect."
        ),
        "",
    ]


def section_limits(d: Data, envs: dict[str, dict[str, Any]], refs: dict[str, str]) -> list[str]:
    """Section 9: known limitations (REQ-010)."""
    sqlite_py = sorted({r["params"]["sqlite_version"] for r in d.records if r["params"]["sqlite_version"]})
    sqlite_cs = sorted({envs[h]["sqlite_versions"]["csharp_microsoft_data_sqlite"] for h in HOSTS})
    lims = {
        hr: [r["params"]["limit_bytes"] / GIB for r in d.records if r["host_run"] == hr] for hr in ["nxt", "nxt-w8"]
    }
    vms = [(h, envs[h]["machine"]) for h in vm_hosts(envs)]
    s12m_file = [
        x
        for hr in HOST_RUNS
        for r in RATIOS
        for x in d.vals((hr, "s12m", r, 3), "M6", "sqlite-file", "none", "rss_delta")
    ]
    return [
        "## 9. Known limitations",
        "",
        (
            f"- **SQLite versions differ between the languages**: Python `sqlite3` uses SQLite {', '.join(sqlite_py)} "
            f"(both builds, every host), C# Microsoft.Data.Sqlite bundles {', '.join(sqlite_cs)} (RM 3). Every SQLite "
            "comparison (M6, M6d, M6w, M6c, M6c-o, the hybrid and SQLite-only verdicts) carries this difference."
        ),
        (
            "- **PSS sampling of large process trees** may underestimate `peak_pss_bytes` (RM 9.7): the watchdog takes "
            "a full PSS sample only within a budget of 10 % of one core, so the PSS peak of large trees (`cpython-pp` "
            "with up to 120 workers) is sampled less often than every 100 ms poll. This affects T2 of `cpython-pp` and "
            "its hybrids, which are judged on that peak." + (f" {WATCHDOG_DGX2}" if "dgx2" in HOST_RUNS else "")
        ),
        (
            "- **The per-job memory limit on nxt varies with the owner's work**: `params.limit_bytes` ranged from "
            + "; ".join(f"`{hr}` {min(v):.1f} to {max(v):.1f} GiB" for hr, v in lims.items())
            + ". The `nxt` and `nxt-w8` runs overlapped with the owner's own use of nxt (R6 of TSK "
            "f4c94fce-f68e-46e3-b7c6-896239a76ef0 overridden by the owner decision of 2026-12-15), so their timings "
            f"carry that background load (section {refs['load']}); no job came near the limit "
            f"(section {refs['status']})."
        ),
        (
            f"- **Background load on `jsys0`** from other users (R8; section {refs['load']})."
            + "".join(
                f" `{h}` is a virtual machine ({m['virtualization']['systemd_detect_virt']}, data directory on "
                f"`{m['data_dir']['source']}`); the hypervisor's cache cannot be evicted from inside it (RM 9.2)."
                for h, m in vms
            )
        ),
        (
            "- **`rss_delta` of `sqlite-file` is likely an upper bound** for the SQLite part of a hybrid: at s12m it "
            "is "
            f"{rng(x / GIB for x in s12m_file)} GiB, far above the 256 MiB `cache_size`, so it likely includes heap "
            f"retained after the build (section {refs['rss_delta']}); the T2 (b) hybrid values are an upper bound."
        ),
        (
            "- **O(degree) removal (REQ-011): not applicable.** Adjacency is a dict per node keyed by edge id, so M4b "
            "and M6c-o remove an edge in O(1); no list-based adjacency was kept."
        ),
        (
            "- `validate_sum` (M1b) in the parallel variants sums the busy time of all workers or threads; it grows "
            "with contention and is not comparable with the single-threaded value as a cost per entity."
        ),
        (
            "- `cpython-st-slots` is an information run at s1m and s12m, ratio 5, width 3 only (REQ-014); it does not "
            "replace the main variants."
        ),
        "- Five runs per cell (three at s12m); minimum and maximum show the spread, there is no further statistics.",
        (
            "- The data is synthetic (RM 4); real data may differ in line sizes, degree distribution and the "
            "distribution of changes over shards."
        ),
        "",
    ]


def section_sources_list(d: Data, final4: dict[str, Any] | None) -> list[str]:
    """Section 10: sources."""
    commits = sorted({r["params"]["bench_commit"] for r in d.records})
    out = ["## 10. Sources", ""]
    for hr in HOST_RUNS:
        out.append(
            f"- `results/python/{hr}/`: {len(d.files[hr])} files, " + ", ".join(f"`{n}`" for n in d.files[hr]) + "."
        )
    out += [
        f"- `bench_commit`: {code(commits)} (all records).",
        (
            "- Cross-host hash check: `results/python/hash-check-final.json`, "
            + ("`results/python/hash-check-final-dgx2.json`, " if final4 else "")
            + f"`results/shared/hashes/{{{','.join(HOSTS)}}}.json`, `results/shared/datasets.json`."
        ),
        f"- Environments: `results/env/{{{','.join(HOSTS)}}}.json`.",
        (
            "- Plan: `.specmgr/feat/feat-2-spike-py/README.md` (Decisions Made, Updates; the quick summaries (a) and "
            "(b) and the wall-clock spans quoted in section 2)"
            + (
                "; for `dgx2` `.specmgr/feat/feat-5-spike-dgx2/README.md` (the projections and the wall-clock span of "
                "section 2, the watchdog deviation of section 9)"
                if "dgx2" in HOST_RUNS
                else ""
            )
            + ". Job logs stay local (`*.log` is not committed)."
        ),
        "- Generated by `spike/perf/python/make_results.py`.",
        "",
    ]
    return out


def render() -> str:
    """The whole report."""
    envs = {h: load_json(RESULTS / "env" / f"{h}.json") for h in HOSTS}
    final = load_json(PYRES / "hash-check-final.json")
    final4_path = PYRES / "hash-check-final-dgx2.json"
    final4 = load_json(final4_path) if final4_path.exists() and "dgx2" in HOST_RUNS else None  # FEAT feat-5-spike-dgx2
    ds = load_json(RESULTS / "shared" / "datasets.json")
    d = Data()
    all_specs = specs(d)
    tal = tally(all_specs)
    headline, grand = summary_table(all_specs, tal)
    refs: dict[str, str] = {}
    findings = section_findings(d, envs, refs)
    status: dict[str, int] = defaultdict(int)
    for r in d.records:
        status[r["status"]] += 1
    lines = [
        "# Perf Spike: Python 3.14 Results",
        "",
        (
            "FEAT feat-2-spike-py (REQ-010, Task 160.100)"
            + (
                "; the host run `dgx2` was added by FEAT feat-5-spike-dgx2 (REQ-016, Task 190.120)"
                if "dgx2" in HOST_RUNS
                else ""
            )
            + ". Generated by `spike/perf/python/make_results.py` from the "
            "committed result files; do not edit by hand. This report states measured facts and the threshold verdicts "
            "of RM 14 (RM = `spike/perf/README.md`); recommendations belong to FEAT feat-4-spike-cmp."
        ),
        "",
        "Summary:",
        "",
        (
            f"- {group(len(d.records))} records on the host runs {code(HOST_RUNS)}, "
            + ", ".join(f"{k} {group(v)}" for k, v in sorted(status.items()))
            + (
                "; no stopped, skipped or failed job"
                if all(k == "ok" for k in status)
                else f"; {group(sum(v for k, v in status.items() if k != 'ok'))} records not `ok`"
            )
            + f" (sections 1 and {refs['status']})."
        ),
        (
            f"- Cross-host hash check before the report: **{final['verdict']}** ({final['time']}, "
            f"{final['problems']} problems)"
            + (
                f"; over the {word(len(final4['hosts']))} hosts with dgx2 **{final4['verdict']}** ({final4['time']}, "
                f"{final4['problems']} problems)"
                if final4
                else ""
            )
            + " (section 7)."
        ),
        (
            f"- Judged verdicts T1 to T6 (s1m and s12m; every host run, ratio, width, variant, library and D2 model; "
            f"without the T1 information rows of M1b): {counts_text(grand)}. Per threshold and model (details in "
            "sections 4 and 5, findings in section 6):"
        ),
        "",
    ]
    lines += headline + [""]
    lines += section_sources(d, envs)
    lines += section_runs(d)
    lines += section_measurements(d)
    lines += section_verdicts(all_specs)
    lines += section_summary(all_specs, tal)
    lines += findings
    lines += section_hash(final, final4, ds)
    lines += section_decisions()
    lines += section_limits(d, envs, refs)
    lines += section_sources_list(d, final4)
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
