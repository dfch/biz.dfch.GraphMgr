"""Check of the C# batch files and results against the ``csharp`` rows of README section 13 (FEAT feat-1-spike-cs
Task 145.140, ACC-002, ACC-008; spike/perf/README.md sections 9.1, 9.3, 12, 13).

Two modes:

``batches [DIR]`` (mode 1): expands the ``csharp`` rows of README 13 (encoded below in ``ROWS``, one entry per
row, independent of ``make_batches.py``) into configurations (README 9.1: ``measurement``, ``variant``, ``lib``,
``ratio``, ``shard_chars``; ``host_run`` is set at submission) with their sizes and process-level series, and compares
them with the configurations of the batch files ``cs-*.json`` of DIR (default: this directory): every configuration
exactly once, nothing missing, nothing extra, the same sizes and series, in a batch of its group (``cs-m1``,
``cs-m1b-<variant>-<lib>``, ``cs-write``, ``cs-query``, ``cs-sqlite``, or a split ``<group>-<suffix>``). M2 has no
configuration (the M1 ``warm`` jobs write it). The smoke batch ``cs-smoke-*`` must hold every configuration once with
sizes ``["s10k"]`` (M3, M4 and M4c included, which the matrix runs at s1m and s12m only). The probe batches
``cs-probe-<group>`` (plan Task 150.111) together must hold every configuration exactly once, each in the probe batch
of its group, with sizes ``["s100k"]`` or ``["s100k", "s1m"]``, where s1m belongs to exactly one dataset (ratio and
width) per probe batch and to every configuration of that dataset in it. Smoke and probe batches are not matrix
batches: they do not count as the batch of a configuration.

``results PATH... [filters]`` (mode 2): the completeness check of ACC-002 and the ``params`` checks of ACC-008. Every
cell of every row, expanded over ratios, host runs, sizes, widths, process-level series and runs (1 to 5, 1 to 3 at
s12m), must have an ``ok`` record for every required metric (with its in-process series) or a covering ``stopped``,
``skipped`` or ``failed`` record (README 12.2: metric ``run`` covers the whole job; an M1 ``warm`` record with metric
``run`` also covers the M2 cells of that job). Optional metrics (``convert_sum``) are not required. Only the newest
batch counts per configuration and size (README 12.1). Filters (``--host-runs``, ``--sizes``, ``--ratios``,
``--widths``, ``--measurements``) restrict the expected cells, e.g. to the cells of a smoke batch. ``ok`` records
outside the expected cells are listed for information. The ``params`` checks on every benchmark-written record
(``params.runtime`` set): ``gc`` ``server`` in ``par-sgc`` and ``workstation`` elsewhere (and ``runtime.gc_server``
alike), ``parser`` ``system-text-json`` (null for M4), ``workers`` 0, ``threads`` = ``P`` in ``par`` and ``par-sgc``
and 1 elsewhere (REQ-002: ``P`` = 8 in ``nxt-w8``, else the logical CPUs of ``results/env/<host>.json``), and in
``nxt-w8`` ``runtime.processor_count`` 8 and ``runtime.gc_no_affinitize`` ``"1"`` (null in the other host runs).
Schema, vocabulary, ``sqlite_version`` and the M2 origin are checked by ``scripts/check_results.py``.
Without ``--host-runs`` every host run of README 2 is expected, ``dgx2`` included (FEAT feat-5-spike-dgx2); its
``P`` is read from ``results/env/dgx2.json`` (``None`` while that file is missing, so its ``par`` records would show
as ``params`` problems).

Run with the pinned CPython (mode 2 imports ``scripts/check_results.py``, which needs ``jsonschema``):

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/dotnet/batches/check_matrix.py batches
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/dotnet/batches/check_matrix.py results spike/perf/results/csharp

Exit code 0 when nothing is missing and no ``params`` problem is found, else 1.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PERF = HERE.parent.parent
sys.path.insert(0, str(PERF / "scripts"))

from common import HOST_OF_RUN

ALL = ("s10k", "s100k", "s1m", "s12m")
BIG = ("s1m", "s12m")
RATIOS = (3, 5, 10)
HOST_RUNS = ("nxt", "nxt-w8", "jsys0", "jsys1", "dgx2")  # README 2; dgx2: FEAT feat-5-spike-dgx2
LAT = ("_p50", "_p95", "_p99", "_count")
QUERIES = ("neighbours", "hop2", "hop3")
CACHE = ({"cache": "cold"}, {"cache": "warm"})
WARM = ({"cache": "warm"},)
NONE: tuple[dict[str, Any], ...] = ({},)
CACHE_CHANGES = tuple({"cache": c, "changes": n} for c in ("cold", "warm") for n in (1, 10, 100))
LABEL = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PROBE = "cs-probe-"

# In-process series of a required metric: (fsync, kind, query), None where not applicable.
NO = (None, None, None)


def lat(q: str, series: tuple[Any, Any, Any] = NO) -> list[tuple[str, tuple[Any, Any, Any]]]:
    """The four metrics of a latency quantity (README 12.2)."""
    return [(q + s, series) for s in LAT]


def plain(*metrics: str) -> list[tuple[str, tuple[Any, Any, Any]]]:
    return [(m, NO) for m in metrics]


def req_m3(variant: str, series: dict[str, Any]) -> list:
    return [m for f in (False, True) for k in ("node", "edge") for m in lat("write", (f, k, None))]


def req_query(variant: str, series: dict[str, Any]) -> list:
    return [m for q in QUERIES for m in lat("query", (None, None, q)) + [("visited_sum", (None, None, q))]]


def req_m6(variant: str, series: dict[str, Any]) -> list:
    file_size = ["file_size"] if variant == "sqlite-file" else []
    return plain("build", "rss_delta", *file_size) + req_query(variant, series)


def req_m6d(variant: str, series: dict[str, Any]) -> list:
    warm = series.get("cache") == "warm"
    return plain("t1", "load_phase", *(["rss"] if warm else []),
                 *(["file_size"] if warm and variant == "sqlite-file" else []))  # fmt: skip


def req_m6w(variant: str, series: dict[str, Any]) -> list:
    return [m for k in ("node", "edge") for q in ("row_update", "shard_read", "shard_write", "total")
            for m in lat(q, (None, k, None))]  # fmt: skip


# README section 13, csharp table, one entry per row (the two M4 rows are separate entries, told apart by variant):
# (measurement, variants, libs, sizes, widths, process-level series, required metrics (variant, series) -> items,
#  has_configuration). M2 has no configuration of its own: its cells come from the M1 warm jobs (README 10).
# fmt: off
ROWS: list[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[int, ...], tuple, Any, bool]] = [
    # | M1 | st, par, par-sgc | none | all | 2, 3 | cache cold, warm | t1, parse_phase, index_phase, load_phase, entities |
    ("M1", ("st", "par", "par-sgc"), ("none",), ALL, (2, 3), CACHE,
     lambda v, s: plain("t1", "parse_phase", "index_phase", "load_phase", "entities"), True),
    # | M2 | st, par, par-sgc | none | all | 2, 3 | cache warm | rss, managed_heap |
    ("M2", ("st", "par", "par-sgc"), ("none",), ALL, (2, 3), WARM, lambda v, s: plain("rss", "managed_heap"), False),
    # | M1b | st, par, par-sgc | jsonschema-net, njsonschema | all | 2, 3 | cache warm |
    #   t1, load_phase, validate_sum, schema_prepare, entities_validated |
    ("M1b", ("st", "par", "par-sgc"), ("jsonschema-net", "njsonschema"), ALL, (2, 3), WARM,
     lambda v, s: plain("t1", "load_phase", "validate_sum", "schema_prepare", "entities_validated"), True),
    # | M3 | st | none | s1m, s12m | 2, 3 | fsync false, true × kind node, edge | write_* |
    ("M3", ("st",), ("none",), BIG, (2, 3), NONE, req_m3, True),
    # | M4 (s) | st | none | s1m, s12m | 2, 3 | none | stat_sweep_*, hash_one_*, shard_files |
    ("M4", ("st",), ("none",), BIG, (2, 3), NONE,
     lambda v, s: lat("stat_sweep") + lat("hash_one") + plain("shard_files"), True),
    # | M4 (h) | par | none | s1m, s12m | 2, 3 | cache cold, warm | hash_sweep, hash_bytes |
    ("M4", ("par",), ("none",), BIG, (2, 3), CACHE, lambda v, s: plain("hash_sweep", "hash_bytes"), True),
    # | M4b | st | none | all | 2, 3 | none | reload_* |
    ("M4b", ("st",), ("none",), ALL, (2, 3), NONE, lambda v, s: lat("reload"), True),
    # | M4c | st | fsw | s1m, s12m | 2, 3 | none | notify_*, notify_reload_* |
    ("M4c", ("st",), ("fsw",), BIG, (2, 3), NONE, lambda v, s: lat("notify") + lat("notify_reload"), True),
    # | M5 | st | none | all | 3 | query neighbours, hop2, hop3 | query_*, visited_sum |
    ("M5", ("st",), ("none",), ALL, (3,), NONE, req_query, True),
    # | M6 | sqlite-mem, sqlite-file | none | all | 3 | none; query neighbours, hop2, hop3 |
    #   build, rss_delta, file_size (file only); per query query_*, visited_sum |
    ("M6", ("sqlite-mem", "sqlite-file"), ("none",), ALL, (3,), NONE, req_m6, True),
    # | M6d | sqlite-mem, sqlite-file | none | all | 2, 3 | cache cold, warm |
    #   t1, load_phase; warm also rss, and file_size (file only) |
    ("M6d", ("sqlite-mem", "sqlite-file"), ("none",), ALL, (2, 3), CACHE, req_m6d, True),
    # | M6w | sqlite-mem, sqlite-file | none | all | 2, 3 | kind node, edge |
    #   row_update_*, shard_read_*, shard_write_*, total_* |
    ("M6w", ("sqlite-mem", "sqlite-file"), ("none",), ALL, (2, 3), NONE, req_m6w, True),
    # | M6c | sqlite-file | none | all | 2, 3 | cache cold, warm × changes 1, 10, 100 |
    #   t1, open, stat_sweep, apply, changed_shards |
    ("M6c", ("sqlite-file",), ("none",), ALL, (2, 3), CACHE_CHANGES,
     lambda v, s: plain("t1", "open", "stat_sweep", "apply", "changed_shards"), True),
    # | M6c-o | sqlite-file | none | all | 2, 3 | cache cold, warm × changes 1, 10, 100 |
    #   t1, read_rows, stat_sweep, apply, changed_shards |
    ("M6c-o", ("sqlite-file",), ("none",), ALL, (2, 3), CACHE_CHANGES,
     lambda v, s: plain("t1", "read_rows", "stat_sweep", "apply", "changed_shards"), True),
]
# fmt: on


def group_of(meas: str, variant: str, lib: str) -> str:
    """The batch group (label) of a configuration (plan Design Notes "Batches"; TSK f4c94fce R3)."""
    if meas == "M1":
        return "cs-m1"
    if meas == "M1b":
        return f"cs-m1b-{variant}-{lib}"
    if meas in ("M3", "M4", "M4b", "M4c"):
        return "cs-write"
    if meas in ("M5", "M6"):
        return "cs-query"
    return "cs-sqlite"


def series_key(s: dict[str, Any]) -> tuple[Any, Any]:
    return (s.get("cache"), s.get("changes"))


def expected_configurations() -> dict[tuple[Any, ...], tuple[tuple[str, ...], frozenset[tuple[Any, Any]]]]:
    """(measurement, variant, lib, ratio, shard_chars) -> (sizes, process-level series) of every configuration."""
    out = {}
    for meas, variants, libs, sizes, widths, series, _, has_config in ROWS:
        if not has_config:
            continue
        for v in variants:
            for lib in libs:
                for ratio in RATIOS:
                    for width in widths:
                        out[(meas, v, lib, ratio, width)] = (sizes, frozenset(series_key(s) for s in series))
    return out


# -- mode 1 -------------------------------------------------------------------------------------------------------


def check_batches(directory: Path) -> int:
    expected = expected_configurations()
    files = sorted(directory.glob("cs-*.json"))
    problems: list[str] = []
    seen: dict[tuple[Any, ...], str] = {}
    smoke_seen: dict[str, set[tuple[Any, ...]]] = {}
    probe_seen: dict[tuple[Any, ...], str] = {}
    probe_s1m: dict[str, set[tuple[int, int]]] = defaultdict(set)
    probe_pairs: dict[str, set[tuple[int, int]]] = defaultdict(set)
    jobs: Counter[str] = Counter()
    for path in files:
        batch = json.loads(path.read_text())
        label = batch.get("label", "")
        where = path.name
        if path.stem != label or not LABEL.match(label):
            problems.append(f"{where}: label {label!r} does not match the file name")
        if batch.get("lang") != "csharp":
            problems.append(f"{where}: lang {batch.get('lang')!r} is not csharp")
        if batch.get("host_run") not in HOST_OF_RUN:
            problems.append(f"{where}: host_run {batch.get('host_run')!r} is not a host run")
        smoke = label.startswith("cs-smoke")
        if smoke:
            smoke_seen[label] = set()
        for cfg in batch.get("configurations", []):
            key = (cfg["measurement"], cfg["variant"], cfg.get("lib", "none"), cfg["ratio"], cfg["shard_chars"])
            sizes = tuple(cfg["sizes"])
            series = frozenset(series_key(s) for s in cfg.get("series") or [{}])
            jobs[label] += sum(len(series) * (1 + (3 if s == "s12m" else 5)) for s in sizes)
            name = "/".join(map(str, key))
            if key not in expected:
                problems.append(f"{where}: extra configuration {name} (not in README 13)")
                continue
            want_sizes, want_series = expected[key]
            if series != want_series:
                problems.append(f"{where}: {name}: series {sorted(series, key=str)} != {sorted(want_series, key=str)}")
            if smoke:
                if sizes != ("s10k",):
                    problems.append(f"{where}: {name}: smoke sizes {list(sizes)} != ['s10k']")
                if key in smoke_seen[label]:
                    problems.append(f"{where}: {name}: twice in the smoke batch")
                smoke_seen[label].add(key)
                continue
            if label.startswith(PROBE):
                if sizes not in (("s100k",), ("s100k", "s1m")):
                    problems.append(f"{where}: {name}: probe sizes {list(sizes)} not ['s100k'] or ['s100k', 's1m']")
                if label != PROBE + group_of(*key[:3]).removeprefix("cs-"):
                    problems.append(f"{where}: {name}: belongs to the probe batch of group {group_of(*key[:3])}")
                if key in probe_seen:
                    problems.append(f"{where}: {name}: also in {probe_seen[key]} (once in the probe batches)")
                probe_seen[key] = where
                probe_pairs[label].add(key[3:5])
                if "s1m" in sizes:
                    probe_s1m[label].add(key[3:5])
                continue
            if sizes != want_sizes:
                problems.append(f"{where}: {name}: sizes {list(sizes)} != {list(want_sizes)}")
            group = group_of(*key[:3])
            if label != group and not label.startswith(group + "-"):
                problems.append(f"{where}: {name}: belongs to group {group}")
            if key in seen:
                problems.append(f"{where}: {name}: also in {seen[key]} (a configuration stays in one batch)")
            seen[key] = where
    for key in sorted(set(expected) - set(seen), key=str):
        problems.append(f"missing configuration {'/'.join(map(str, key))} (group {group_of(*key[:3])})")
    for label, keys in smoke_seen.items():
        for key in sorted(set(expected) - keys, key=str):
            problems.append(f"{label}.json: missing configuration {'/'.join(map(str, key))}")
    if probe_seen:
        for key in sorted(set(expected) - set(probe_seen), key=str):
            problems.append(f"probe batches: missing configuration {'/'.join(map(str, key))}")
    for label in sorted(probe_pairs):
        if len(probe_s1m[label]) != 1:
            problems.append(f"{label}.json: s1m for datasets {sorted(probe_s1m[label])}, expected exactly one")
    for path in files:
        batch = json.loads(path.read_text())
        label = batch.get("label", "")
        for cfg in batch.get("configurations", []) if label in probe_s1m else []:
            if (cfg["ratio"], cfg["shard_chars"]) in probe_s1m[label] and "s1m" not in cfg["sizes"]:
                problems.append(f"{path.name}: {cfg['measurement']}/{cfg['variant']}/r{cfg['ratio']}-c"
                                f"{cfg['shard_chars']}: probe dataset without s1m")  # fmt: skip
    for p in problems:
        print(p)
    for label in sorted(jobs):
        print(f"  {label:36} {jobs[label]:6} jobs")
    matrix = sum(v for k, v in jobs.items() if not k.startswith(("cs-smoke", PROBE)))
    print(f"check_matrix batches: {len(files)} files, {len(seen)} of {len(expected)} README 13 configurations, "
          f"{matrix} matrix jobs per host run, {len(problems)} differences")  # fmt: skip
    return 1 if problems else 0


# -- mode 2 -------------------------------------------------------------------------------------------------------


def logical_cpus(host: str) -> int | None:
    path = PERF / "results" / "env" / f"{host}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text())["machine"]["cpu"]["logical_cpus"]


def params_problems(rec: dict[str, Any], cpus: dict[str, int | None]) -> list[str]:
    """ACC-008 values of a benchmark-written record (REQ-002, README 11, 12.1)."""
    p = rec["params"]
    rt = p["runtime"]
    variant, meas, host_run = rec["variant"], rec["measurement"], rec["host_run"]
    errs = []
    gc = "server" if variant == "par-sgc" else "workstation"
    if p["gc"] != gc or rt.get("gc_server") != (gc == "server"):
        errs.append(f"gc {p['gc']} / runtime.gc_server {rt.get('gc_server')} in {variant}, expected {gc}")
    parser = None if meas == "M4" else "system-text-json"
    if p["parser"] != parser:
        errs.append(f"parser {p['parser']!r} in {meas}, expected {parser!r}")
    if p["workers"] != 0:
        errs.append(f"workers {p['workers']} != 0")
    if variant in ("par", "par-sgc"):
        want = 8 if host_run == "nxt-w8" else cpus.get(rec["host"])
        if want is None or p["threads"] != want or p["threads"] != rt.get("processor_count"):
            errs.append(f"threads {p['threads']} in {variant} on {host_run}, expected P = {want} "
                        f"(runtime.processor_count {rt.get('processor_count')})")  # fmt: skip
    elif p["threads"] != 1:
        errs.append(f"threads {p['threads']} in {variant}, expected 1")
    if host_run == "nxt-w8":
        if rt.get("processor_count") != 8 or rt.get("gc_no_affinitize") != "1":
            errs.append(f"nxt-w8: runtime.processor_count {rt.get('processor_count')}, gc_no_affinitize "
                        f"{rt.get('gc_no_affinitize')!r}, expected 8 and '1'")  # fmt: skip
    elif rt.get("gc_no_affinitize") is not None:
        errs.append(f"{host_run}: runtime.gc_no_affinitize {rt.get('gc_no_affinitize')!r}, expected null")
    return errs


def check_results(paths: list[Path], args: argparse.Namespace) -> int:
    from check_results import result_files

    files = result_files(paths)
    records: list[tuple[str, dict[str, Any]]] = []
    for f in files:
        stamp = f.name.split("-", 1)[0]
        for line in f.read_text().splitlines():
            rec = json.loads(line)
            if rec.get("lang") == "csharp":
                records.append((stamp, rec))

    # README 12.1: per configuration and size only the newest batch counts (M2 belongs to the M1 configuration).
    def cfg_size(rec: dict[str, Any]) -> tuple[Any, ...]:
        meas = "M1" if rec["measurement"] == "M2" else rec["measurement"]
        return (rec["host_run"], meas, rec["variant"], rec["lib"], rec["ratio"], rec["shard_chars"], rec["size"])

    newest: dict[tuple[Any, ...], str] = {}
    for stamp, rec in records:
        k = cfg_size(rec)
        newest[k] = max(newest.get(k, stamp), stamp)
    kept = [rec for stamp, rec in records if newest[cfg_size(rec)] == stamp]
    dropped = len(records) - len(kept)

    ok: set[tuple[Any, ...]] = set()
    cover_job: dict[tuple[Any, ...], str] = {}
    cover_metric: dict[tuple[Any, ...], str] = {}
    cpus = {h: logical_cpus(h) for h in set(HOST_OF_RUN.values())}
    param_errs: list[str] = []
    for rec in kept:
        p = rec["params"]
        cell = (rec["host_run"], rec["measurement"], rec["variant"], rec["lib"], rec["ratio"], rec["shard_chars"],
                rec["size"], p["cache"], p["changes"], rec["run"])  # fmt: skip
        inproc = (p["fsync"], p["kind"], p["query"])
        if rec["status"] == "ok":
            ok.add((*cell, rec["metric"], inproc))
        elif rec["metric"] == "run":
            cover_job[cell] = rec["status"]
            if rec["measurement"] == "M1" and p["cache"] == "warm":
                cover_job[(cell[0], "M2", *cell[2:])] = rec["status"]
        else:
            cover_metric[(*cell, rec["metric"], inproc)] = rec["status"]
        if p["runtime"] is not None:
            for e in params_problems(rec, cpus):
                param_errs.append(f"{rec['host_run']}/{rec['measurement']}/{rec['variant']}/{rec['size']}-r"
                                  f"{rec['ratio']}-c{rec['shard_chars']}/run {rec['run']}/{rec['metric']}: {e}")  # fmt: skip

    def wanted(values: list[str] | None, default: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(v for v in default if values is None or str(v) in values)

    host_runs = wanted(args.host_runs, HOST_RUNS)
    ratios = wanted(args.ratios, RATIOS)
    cells = complete = 0
    status: Counter[str] = Counter()
    missing: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    expected_ok: set[tuple[Any, ...]] = set()
    for meas, variants, libs, sizes, widths, series_list, required, _ in ROWS:
        if args.measurements and meas not in args.measurements:
            continue
        sizes, widths = wanted(args.sizes, sizes), wanted(args.widths, widths)
        for hr, v, lib, ratio, width, size, s in product(host_runs, variants, libs, ratios, widths, sizes, series_list):
            items = required(v, s)
            for run in range(1, (3 if size == "s12m" else 5) + 1):
                cell = (hr, meas, v, lib, ratio, width, size, s.get("cache"), s.get("changes"), run)
                cells += 1
                expected_ok.update((*cell, m, i) for m, i in items)
                if cell in cover_job:
                    status[cover_job[cell]] += 1
                    complete += 1
                    continue
                absent = []
                for metric, inproc in items:
                    key = (*cell, metric, inproc)
                    if key in ok:
                        status["ok"] += 1
                    elif key in cover_metric:
                        status[cover_metric[key]] += 1
                    else:
                        absent.append(metric + ("" if inproc == NO else f"{list(inproc)}"))
                if not absent:
                    complete += 1
                    continue
                more = " ..." if len(absent) > 4 else ""
                missing[(hr, meas, v, lib, size)].append(
                    f"r{ratio}-c{width} {dict(s)} run {run}: {', '.join(absent[:4])}{more}"
                )
    extra: Counter[tuple[Any, ...]] = Counter()
    for key in ok:
        if key not in expected_ok:
            extra[(key[0], key[1], key[2], key[6])] += 1
    for group, examples in sorted(missing.items(), key=str):
        print(f"missing {'/'.join(map(str, group))}: {len(examples)} incomplete cells, e.g. {examples[0]}")
    for e in param_errs[:50]:
        print(f"params {e}")
    if len(param_errs) > 50:
        print(f"params ... {len(param_errs) - 50} more")
    for group, n in sorted(extra.items(), key=str):
        if args.measurements and group[1] not in args.measurements:
            continue
        print(f"info: {n} ok records outside the selected README 13 cells: {'/'.join(map(str, group))}")
    incomplete = cells - complete
    print(f"check_matrix results: {len(files)} files, {len(kept)} csharp records ({dropped} superseded by newer "
          f"batches); {cells} expected cells, {complete} complete, {incomplete} incomplete; covered metrics "
          f"{dict(status)}; {len(param_errs)} params problems")  # fmt: skip
    return 1 if incomplete or param_errs else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    b = sub.add_parser("batches", help="mode 1: batch files against README 13")
    b.add_argument("dir", nargs="?", type=Path, default=HERE)
    r = sub.add_parser("results", help="mode 2: completeness (ACC-002) and params values (ACC-008)")
    r.add_argument("paths", nargs="+", type=Path)
    r.add_argument("--host-runs", nargs="+", choices=HOST_RUNS)
    r.add_argument("--sizes", nargs="+", choices=ALL)
    r.add_argument("--ratios", nargs="+", choices=[str(x) for x in RATIOS])
    r.add_argument("--widths", nargs="+", choices=["2", "3"])
    r.add_argument("--measurements", nargs="+", choices=sorted({row[0] for row in ROWS}))
    args = parser.parse_args()
    if args.mode == "batches":
        return check_batches(args.dir)
    return check_results(args.paths, args)


if __name__ == "__main__":
    sys.exit(main())
