"""Check of the Python batch files and results against the ``python`` rows of RM 13 (FEAT feat-2-spike-py Task
150.105, ACC-001, ACC-002, ACC-008, ACC-013; spike/perf/README.md, "RM", sections 2, 9.1, 9.3, 11, 12, 13).

Three modes:

``batches [DIR]`` (mode 1): expands the ``python`` rows of RM 13 (encoded below in ``ROWS``, one entry per row,
independent of ``make_batches.py``) into configurations (RM 9.1: ``measurement``, ``variant``, ``lib``, ``ratio``,
``shard_chars``; ``host_run`` is set at submission) with their sizes and process-level series, and compares them with
the batch files ``py-*.json`` of DIR (default: this directory). Checked: the file shape (exactly the keys ``label``,
``lang``, ``host_run``, ``configurations``; label = file name; ``lang`` python; every configuration has exactly the
keys ``measurement``, ``variant``, ``lib``, ``ratio``, ``shard_chars``, ``sizes``, ``series``); the series shape (a
non-empty list of objects whose keys are only the process-level keys ``cache`` and ``changes`` of RM 9.3, no
duplicates, ``[{}]`` for a measurement without a process-level series; in-process series such as ``fsync``,
``kind`` or ``query`` are never listed, because the launcher would drop them and run duplicate cells); every
configuration exactly once, nothing missing, nothing extra, the same sizes (ascending) and series, in a batch of its
group (``py-m1``, ``py-m1b-<variant>-<lib>``, ``py-write``, ``py-query``, ``py-sqlite``, or a split
``<group>-<suffix>``). M2 has no configuration (the M1 ``warm`` jobs write it); in particular: M5 and M6 at width 3
only, M4 (s) in ``cpython-st`` without a series, M4 (h) with cache cold and warm, M6c and M6c-o in ``sqlite-file``
with cache x changes 1, 10, 100, M1b warm only, ``cpython-st-slots`` at s1m and s12m, ratio 5, width 3. The smoke
batch ``py-smoke-*`` must hold every configuration once with sizes ``["s10k"]`` (M3, M4, M4c and
``cpython-st-slots`` included, which the matrix runs at s1m and s12m only). The probe batches ``py-probe-<family>``
(Task 150.112; families ``m1``, ``m1b`` (all twelve M1b groups), ``write``, ``query``, ``sqlite``) together must hold
every configuration exactly once, each in the probe batch of its family, with sizes ``["s100k"]`` or
``["s100k", "s1m"]``, where s1m belongs to exactly one dataset (ratio and width) per probe batch and to every
configuration of that dataset in it. Smoke and probe batches are not matrix batches. Printed: configurations per
group, jobs and required ``ok`` records per batch and per host run.

``results PATH... [filters]`` (mode 2): the completeness check of ACC-002 and the ``params`` checks of ACC-008. Every
cell of every row, expanded over ratios, host runs, sizes, widths, process-level series and runs (1 to 5, 1 to 3 at
s12m), must have an ``ok`` record for every required metric (with its in-process series) or a covering ``stopped``,
``skipped`` or ``failed`` record (RM 12.2: metric ``run`` covers the whole job; an M1 ``warm`` record with metric
``run`` also covers the M2 cells of that job). Optional metrics (``convert_sum``) are not required. Only the newest
batch counts per configuration and size (RM 12.1). Filters (``--host-runs``, ``--sizes``, ``--ratios``,
``--widths``, ``--measurements``) restrict the expected cells; ``--any-size`` expands every row at the selected
sizes even where RM 13 lists other sizes (smoke and probe batches). ``ok`` records outside the expected cells are
listed for information. The ``params`` checks on every benchmark-written record (``params.runtime`` set):
``gc`` = ``disable-during-load``, ``runtime.gc_policy`` = ``disable-during-load,collect-freeze-after-ready``,
``parser`` null for M4, else ``orjson`` (``cpython-st``, ``cpython-pp``, ``cpython-st-slots``, ``sqlite-mem``,
``sqlite-file``) or ``json`` (``cpython-ft-st``, ``cpython-ft-tp``, ``cpython-st-json``); ``threads`` and ``workers``
(``cpython-pp``: 1 and ``P``; ``cpython-ft-tp``: ``P`` and 0; all others 1 and 0; ``P`` = 8 in ``nxt-w8``, else
the logical CPUs of ``results/env/<host>.json``); ``runtime.start_method`` ``forkserver`` only in ``cpython-pp``;
``runtime.free_threaded`` and ``gil_enabled`` per build; and (ACC-001) ``runtime.version`` and, in the SQLite
variants, ``sqlite_version`` equal to ``results/env/<host>.json``. The failed records caused by the launcher
contract (ACC-013: no ready signal, ``t1`` mismatch, invalid records, failed ``prep-cache``) are counted. Schema,
vocabulary, ``params.runtime`` keys, ``sqlite_version`` presence and the M2 origin are checked by
``scripts/check_results.py``.

``env`` (mode 3, ACC-001): the interpreter versions and builds, the package versions of both environments, the
SQLite versions and the ``python/uv.lock`` hash in ``results/env/<host>.json`` are identical on all hosts. A
differing interpreter build stamp passes as ``OVERRIDE`` only through an approved ``compare_overrides`` entry of that
host's env file (README 3; for example the aarch64 builds on dgx2, FEAT feat-5-spike-dgx2).

Run with the pinned CPython (mode 2 imports ``scripts/check_results.py``, which needs ``jsonschema``):

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/python/batches/check_matrix.py batches
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/python/batches/check_matrix.py results spike/perf/results/python
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/python/batches/check_matrix.py env

Exit code 0 when nothing is missing and no problem is found, else 1.
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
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
NONE: tuple[dict[str, Any], ...] = ({},)
CACHE = ({"cache": "cold"}, {"cache": "warm"})
WARM = ({"cache": "warm"},)
CACHE_CHANGES = tuple({"cache": c, "changes": n} for c in ("cold", "warm") for n in (1, 10, 100))
SERIES_KEYS = {"cache", "changes"}
CFG_KEYS = ["measurement", "variant", "lib", "ratio", "shard_chars", "sizes", "series"]
BATCH_KEYS = ["label", "lang", "host_run", "configurations"]
LABEL = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SMOKE = "py-smoke-"
PROBE = "py-probe-"
FAMILIES = ("m1", "m1b", "write", "query", "sqlite")

M1_VARIANTS = ("cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp", "cpython-st-json")
M1B_VARIANTS = ("cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp")
SQLITE = ("sqlite-mem", "sqlite-file")
JSON_VARIANTS = ("cpython-ft-st", "cpython-ft-tp", "cpython-st-json")  # stdlib json parser (Design Notes)
FT_VARIANTS = ("cpython-ft-st", "cpython-ft-tp")  # free-threaded build
GC = "disable-during-load"
# Identity keys of ``env_capture.py --compare`` that a ``compare_overrides`` entry (README 3) may cover in mode 3.
COMPARE_ONLY = {"cpython_build": "cpython.build", "cpython_ft_build": "cpython_ft.build"}
GC_POLICY = "disable-during-load,collect-freeze-after-ready"
# ACC-013: failed records that the launcher writes because the process contract was not met (RM 9.3, 9.6).
CONTRACT_FAILURES = re.compile(r"^(no ready signal|t1 .* does not match the ready signal|invalid records|"
                               r"prepare: prep-cache failed|exit code 3 without failed record|no records)")  # fmt: skip

# In-process series of a required metric: (fsync, kind, query), None where not applicable.
NO = (None, None, None)
Item = tuple[str, tuple[Any, Any, Any]]


def lat(q: str, series: tuple[Any, Any, Any] = NO) -> list[Item]:
    """The four metrics of a latency quantity (RM 12.2)."""
    return [(q + s, series) for s in LAT]


def plain(*metrics: str) -> list[Item]:
    """Metrics without an in-process series."""
    return [(m, NO) for m in metrics]


def req_m1(variant: str, series: dict[str, Any]) -> list[Item]:
    extra = ("worker_parse_sum",) if variant == "cpython-pp" else ()
    return plain("t1", "parse_phase", "index_phase", "load_phase", "entities", *extra)


def req_m3(variant: str, series: dict[str, Any]) -> list[Item]:
    return [m for f in (False, True) for k in ("node", "edge") for m in lat("write", (f, k, None))]


def req_query(variant: str, series: dict[str, Any]) -> list[Item]:
    return [m for q in QUERIES for m in lat("query", (None, None, q)) + [("visited_sum", (None, None, q))]]


def req_m6(variant: str, series: dict[str, Any]) -> list[Item]:
    file_size = ("file_size",) if variant == "sqlite-file" else ()
    return plain("build", "rss_delta", *file_size) + req_query(variant, series)


def req_m6d(variant: str, series: dict[str, Any]) -> list[Item]:
    warm = series.get("cache") == "warm"
    return plain("t1", "load_phase", *(["rss"] if warm else []),
                 *(["file_size"] if warm and variant == "sqlite-file" else []))  # fmt: skip


def req_m6w(variant: str, series: dict[str, Any]) -> list[Item]:
    return [m for k in ("node", "edge") for q in ("row_update", "shard_read", "shard_write", "total")
            for m in lat(q, (None, k, None))]  # fmt: skip


Required = Callable[[str, dict[str, Any]], list[Item]]

# RM 13, python table (with the csharp rows it refers to by "as C#"), one entry per row; the two M4 rows and the
# two M1 rows are separate entries, told apart by variant:
# (measurement, variants, libs, sizes, ratios, widths, process-level series, required metrics, has_configuration).
# M2 has no configuration of its own: its cells come from the M1 warm jobs (RM 10).
# fmt: off
ROWS: list[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[int, ...], tuple[int, ...],
                 tuple[dict[str, Any], ...], Required, bool]] = [
    # | M1 | cpython-st, cpython-pp, cpython-ft-st, cpython-ft-tp, cpython-st-json | none | all | 2, 3 |
    #   cache cold, warm | as C#; cpython-pp also worker_parse_sum |
    ("M1", M1_VARIANTS, ("none",), ALL, RATIOS, (2, 3), CACHE, req_m1, True),
    # | M1 | cpython-st-slots | none | s1m, s12m | 3 (ratio 5 only) | cache cold, warm | as C# |
    ("M1", ("cpython-st-slots",), ("none",), BIG, (5,), (3,), CACHE, req_m1, True),
    # | M2 | the six M1 variants (cpython-st-slots: s1m, s12m, width 3, ratio 5) | none | as M1 | as M1 |
    #   cache warm | rss, post_load_gc |
    ("M2", M1_VARIANTS, ("none",), ALL, RATIOS, (2, 3), WARM, lambda v, s: plain("rss", "post_load_gc"), False),
    ("M2", ("cpython-st-slots",), ("none",), BIG, (5,), (3,), WARM, lambda v, s: plain("rss", "post_load_gc"), False),
    # | M1b | cpython-st, cpython-pp, cpython-ft-st, cpython-ft-tp | jsonschema, fastjsonschema, jsonschema-rs |
    #   all | 2, 3 | cache warm | as C#: t1, load_phase, validate_sum, schema_prepare, entities_validated |
    ("M1b", M1B_VARIANTS, ("jsonschema", "fastjsonschema", "jsonschema-rs"), ALL, RATIOS, (2, 3), WARM,
     lambda v, s: plain("t1", "load_phase", "validate_sum", "schema_prepare", "entities_validated"), True),
    # | M3 | cpython-st, cpython-ft-st | none | s1m, s12m | 2, 3 | as C#: fsync false, true × kind node, edge |
    #   as C#: write_* |
    ("M3", ("cpython-st", "cpython-ft-st"), ("none",), BIG, RATIOS, (2, 3), NONE, req_m3, True),
    # | M4 (s) | cpython-st | none | s1m, s12m | 2, 3 | none | as C#: stat_sweep_*, hash_one_*, shard_files |
    ("M4", ("cpython-st",), ("none",), BIG, RATIOS, (2, 3), NONE,
     lambda v, s: lat("stat_sweep") + lat("hash_one") + plain("shard_files"), True),
    # | M4 (h) | cpython-pp, cpython-ft-tp | none | s1m, s12m | 2, 3 | cache cold, warm | as C#: hash_sweep, hash_bytes |
    ("M4", ("cpython-pp", "cpython-ft-tp"), ("none",), BIG, RATIOS, (2, 3), CACHE,
     lambda v, s: plain("hash_sweep", "hash_bytes"), True),
    # | M4b | cpython-st, cpython-ft-st | none | all | 2, 3 | none | as C#: reload_* |
    ("M4b", ("cpython-st", "cpython-ft-st"), ("none",), ALL, RATIOS, (2, 3), NONE, lambda v, s: lat("reload"), True),
    # | M4c | cpython-st | watchdog, inotify-simple | s1m, s12m | 2, 3 | none | as C#: notify_*, notify_reload_* |
    ("M4c", ("cpython-st",), ("watchdog", "inotify-simple"), BIG, RATIOS, (2, 3), NONE,
     lambda v, s: lat("notify") + lat("notify_reload"), True),
    # | M5 | cpython-st, cpython-ft-st | none | all | 3 | as C#: query neighbours, hop2, hop3 | query_*, visited_sum |
    ("M5", ("cpython-st", "cpython-ft-st"), ("none",), ALL, RATIOS, (3,), NONE, req_query, True),
    # | M6, M6d, M6w, M6c, M6c-o | as C# |:
    # | M6 | sqlite-mem, sqlite-file | none | all | 3 | none; query neighbours, hop2, hop3 |
    #   build, rss_delta, file_size (file only); per query query_*, visited_sum |
    ("M6", SQLITE, ("none",), ALL, RATIOS, (3,), NONE, req_m6, True),
    # | M6d | sqlite-mem, sqlite-file | none | all | 2, 3 | cache cold, warm |
    #   t1, load_phase; warm also rss, and file_size (file only) |
    ("M6d", SQLITE, ("none",), ALL, RATIOS, (2, 3), CACHE, req_m6d, True),
    # | M6w | sqlite-mem, sqlite-file | none | all | 2, 3 | kind node, edge |
    #   row_update_*, shard_read_*, shard_write_*, total_* |
    ("M6w", SQLITE, ("none",), ALL, RATIOS, (2, 3), NONE, req_m6w, True),
    # | M6c | sqlite-file | none | all | 2, 3 | cache cold, warm × changes 1, 10, 100 |
    #   t1, open, stat_sweep, apply, changed_shards |
    ("M6c", ("sqlite-file",), ("none",), ALL, RATIOS, (2, 3), CACHE_CHANGES,
     lambda v, s: plain("t1", "open", "stat_sweep", "apply", "changed_shards"), True),
    # | M6c-o | sqlite-file | none | all | 2, 3 | cache cold, warm × changes 1, 10, 100 |
    #   t1, read_rows, stat_sweep, apply, changed_shards |
    ("M6c-o", ("sqlite-file",), ("none",), ALL, RATIOS, (2, 3), CACHE_CHANGES,
     lambda v, s: plain("t1", "read_rows", "stat_sweep", "apply", "changed_shards"), True),
]
# fmt: on


def group_of(meas: str, variant: str, lib: str) -> str:
    """The batch group (label) of a configuration (plan Design Notes "Batches"; TSK f4c94fce R3)."""
    if meas == "M1":
        return "py-m1"
    if meas == "M1b":
        return f"py-m1b-{variant}-{lib}"
    if meas in ("M3", "M4", "M4b", "M4c"):
        return "py-write"
    if meas in ("M5", "M6"):
        return "py-query"
    return "py-sqlite"


def family_of(group: str) -> str:
    """The probe family of a group (all M1b groups share ``m1b``)."""
    return "m1b" if group.startswith("py-m1b-") else group.removeprefix("py-")


def series_key(s: dict[str, Any]) -> tuple[Any, Any]:
    return (s.get("cache"), s.get("changes"))


def runs_of(size: str) -> int:
    """Measured runs per cell (RM 9.1)."""
    return 3 if size == "s12m" else 5


Expected = dict[tuple[Any, ...], tuple[tuple[str, ...], tuple[dict[str, Any], ...]]]


def expected_configurations() -> Expected:
    """(measurement, variant, lib, ratio, shard_chars) -> (sizes, process-level series) of every configuration."""
    out: Expected = {}
    for meas, variants, libs, sizes, ratios, widths, series, _, has_config in ROWS:
        if not has_config:
            continue
        for v, lib, ratio, width in product(variants, libs, ratios, widths):
            key = (meas, v, lib, ratio, width)
            if key in out:
                raise SystemExit(f"check_matrix: ROWS define {key} twice")
            out[key] = (sizes, series)
    return out


def required_records(key: tuple[Any, ...], sizes: tuple[str, ...]) -> int:
    """Required ``ok`` records of a configuration at the given sizes (M2 records of the M1 warm jobs included)."""
    meas, variant = key[0], key[1]
    total = 0
    for row_meas, variants, libs, _, ratios, widths, series_list, required, _ in ROWS:
        if variant not in variants or key[2] not in libs or key[3] not in ratios or key[4] not in widths:
            continue
        if row_meas != meas and not (meas == "M1" and row_meas == "M2"):
            continue
        for size, s in product(sizes, series_list):
            total += runs_of(size) * len(required(variant, s))
    return total


# -- mode 1 -------------------------------------------------------------------------------------------------------


def series_problems(where: str, name: str, series: Any) -> list[str]:
    """Shape of the ``series`` list of a configuration (RM 9.3: process-level keys only)."""
    if not isinstance(series, list) or not series or not all(isinstance(s, dict) for s in series):
        return [f"{where}: {name}: series {series!r} is not a non-empty list of objects ([{{}}] for none)"]
    errs = []
    for s in series:
        if set(s) - SERIES_KEYS:
            errs.append(f"{where}: {name}: series entry {s} has keys {sorted(set(s) - SERIES_KEYS)} that are not "
                        "process-level (in-process series are never listed; the launcher would run duplicate cells)")  # fmt: skip
        if s.get("cache") not in (None, "cold", "warm") or s.get("changes") not in (None, 1, 10, 100):
            errs.append(f"{where}: {name}: series entry {s} has an unknown value")
    keys = [series_key(s) for s in series]
    if len(set(keys)) != len(keys):
        errs.append(f"{where}: {name}: duplicate series entries {series} (duplicate cells)")
    return errs


def check_batches(directory: Path) -> int:
    """Mode 1: the batch files against RM 13."""
    expected = expected_configurations()
    files = sorted(directory.glob("py-*.json"))
    problems: list[str] = []
    seen: dict[tuple[Any, ...], str] = {}
    smoke_seen: dict[str, set[tuple[Any, ...]]] = {}
    probe_seen: dict[tuple[Any, ...], str] = {}
    probe_s1m: dict[str, set[tuple[int, int]]] = defaultdict(set)
    jobs: Counter[str] = Counter()
    records: Counter[str] = Counter()
    configs: Counter[str] = Counter()
    group_configs: Counter[str] = Counter()
    group_jobs: Counter[str] = Counter()
    for path in files:
        batch = json.loads(path.read_text())
        label = batch.get("label", "")
        where = path.name
        if list(batch) != BATCH_KEYS:
            problems.append(f"{where}: keys {list(batch)} != {BATCH_KEYS}")
        if path.stem != label or not LABEL.match(label):
            problems.append(f"{where}: label {label!r} does not match the file name")
        if batch.get("lang") != "python":
            problems.append(f"{where}: lang {batch.get('lang')!r} is not python")
        if batch.get("host_run") not in HOST_OF_RUN:
            problems.append(f"{where}: host_run {batch.get('host_run')!r} is not a host run")
        smoke = label.startswith(SMOKE)
        probe = label.startswith(PROBE)
        if smoke:
            smoke_seen[label] = set()
        for cfg in batch.get("configurations", []):
            key = (cfg.get("measurement"), cfg.get("variant"), cfg.get("lib"), cfg.get("ratio"), cfg.get("shard_chars"))
            name = "/".join(map(str, key))
            if list(cfg) != CFG_KEYS:
                problems.append(f"{where}: {name}: keys {list(cfg)} != {CFG_KEYS}")
            sizes = tuple(cfg.get("sizes") or ())
            if list(sizes) != sorted(set(sizes), key=ALL.index) or not set(sizes) <= set(ALL):
                problems.append(f"{where}: {name}: sizes {list(sizes)} not unique, known and ascending")
                continue
            errs = series_problems(where, name, cfg.get("series"))
            problems += errs
            if errs:
                continue
            series = frozenset(series_key(s) for s in cfg["series"])
            n_jobs = sum(len(series) * (1 + runs_of(s)) for s in sizes)
            jobs[label] += n_jobs
            configs[label] += 1
            if key not in expected:
                problems.append(f"{where}: extra configuration {name} (not in RM 13)")
                continue
            records[label] += required_records(key, sizes)
            want_sizes, want_series = expected[key]
            if series != frozenset(series_key(s) for s in want_series):
                problems.append(f"{where}: {name}: series {cfg['series']} != {list(want_series)}")
            if smoke:
                if sizes != ("s10k",):
                    problems.append(f"{where}: {name}: smoke sizes {list(sizes)} != ['s10k']")
                if key in smoke_seen[label]:
                    problems.append(f"{where}: {name}: twice in the smoke batch")
                smoke_seen[label].add(key)
                continue
            group = group_of(*key[:3])
            if probe:
                if sizes not in (("s100k",), ("s100k", "s1m")):
                    problems.append(f"{where}: {name}: probe sizes {list(sizes)} not ['s100k'] or ['s100k', 's1m']")
                if label != PROBE + family_of(group):
                    problems.append(f"{where}: {name}: belongs to the probe batch {PROBE + family_of(group)}")
                if key in probe_seen:
                    problems.append(f"{where}: {name}: also in {probe_seen[key]} (once in the probe batches)")
                probe_seen[key] = where
                if "s1m" in sizes:
                    probe_s1m[label].add(key[3:5])
                continue
            if sizes != want_sizes:
                problems.append(f"{where}: {name}: sizes {list(sizes)} != {list(want_sizes)}")
            if label != group and not label.startswith(group + "-"):
                problems.append(f"{where}: {name}: belongs to group {group}")
            if key in seen:
                problems.append(f"{where}: {name}: also in {seen[key]} (a configuration stays in one batch)")
            seen[key] = where
            group_configs[group] += 1
            group_jobs[group] += n_jobs
    for key in sorted(set(expected) - set(seen), key=str):
        problems.append(f"missing configuration {'/'.join(map(str, key))} (group {group_of(*key[:3])})")
    for label, keys in smoke_seen.items():
        for key in sorted(set(expected) - keys, key=str):
            problems.append(f"{label}.json: missing configuration {'/'.join(map(str, key))}")
    probe_labels = {p.stem for p in files if p.stem.startswith(PROBE)}
    if probe_labels:
        for key in sorted(set(expected) - set(probe_seen), key=str):
            problems.append(f"probe batches: missing configuration {'/'.join(map(str, key))}")
    for label in sorted(probe_labels):
        if len(probe_s1m[label]) != 1:
            problems.append(f"{label}.json: s1m for datasets {sorted(probe_s1m[label])}, expected exactly one")
        batch = json.loads((directory / f"{label}.json").read_text())
        for cfg in batch.get("configurations", []):
            if (cfg["ratio"], cfg["shard_chars"]) in probe_s1m[label] and "s1m" not in cfg["sizes"]:
                problems.append(f"{label}.json: {cfg['measurement']}/{cfg['variant']}/r{cfg['ratio']}-c"
                                f"{cfg['shard_chars']}: probe dataset without s1m")  # fmt: skip
    for p in problems:
        print(p)
    print("configurations per group (README 13 python rows):")
    for group in sorted(group_configs):
        print(f"  {group:38} {group_configs[group]:4} configurations {group_jobs[group]:6} jobs")
    print("batch files:")
    for label in sorted(jobs):
        print(
            f"  {label:38} {configs[label]:4} configurations {jobs[label]:6} jobs {records[label]:8} required ok records"
        )
    is_matrix = [k for k in jobs if not k.startswith((SMOKE, PROBE))]
    m_jobs = sum(jobs[k] for k in is_matrix)
    m_recs = sum(records[k] for k in is_matrix)
    n_hr = len(HOST_RUNS)
    print(f"check_matrix batches: {len(files)} files, {len(seen)} of {len(expected)} RM 13 configurations, "
          f"{m_jobs} matrix jobs and {m_recs} required ok records per host run ({n_hr * m_jobs} jobs, "
          f"{n_hr * m_recs} records for the {n_hr} host runs), {len(problems)} differences")  # fmt: skip
    return 1 if problems else 0


# -- mode 2 -------------------------------------------------------------------------------------------------------


def env_of(host: str) -> dict[str, Any] | None:
    path = PERF / "results" / "env" / f"{host}.json"
    return json.loads(path.read_text()) if path.is_file() else None


def params_problems(rec: dict[str, Any], envs: dict[str, dict[str, Any] | None]) -> list[str]:
    """ACC-008 values (and the ACC-001 versions) of a benchmark-written record (REQ-002, RM 11, 12.1)."""
    p = rec["params"]
    rt = p["runtime"]
    variant, meas, host_run = rec["variant"], rec["measurement"], rec["host_run"]
    env = envs.get(rec["host"])
    errs = []
    if p["gc"] != GC:
        errs.append(f"gc {p['gc']!r}, expected {GC!r}")
    if rt.get("gc_policy") != GC_POLICY:
        errs.append(f"runtime.gc_policy {rt.get('gc_policy')!r}, expected {GC_POLICY!r}")
    parser = None if meas == "M4" else ("json" if variant in JSON_VARIANTS else "orjson")
    if p["parser"] != parser:
        errs.append(f"parser {p['parser']!r} in {meas}/{variant}, expected {parser!r}")
    cpus = env["machine"]["cpu"]["logical_cpus"] if env else None
    big_p = 8 if host_run == "nxt-w8" else cpus
    threads, workers = {"cpython-pp": (1, big_p), "cpython-ft-tp": (big_p, 0)}.get(variant, (1, 0))
    if (p["threads"], p["workers"]) != (threads, workers):
        errs.append(f"threads/workers {p['threads']}/{p['workers']} in {variant} on {host_run}, "
                    f"expected {threads}/{workers}")  # fmt: skip
    start = "forkserver" if variant == "cpython-pp" else None
    if rt.get("start_method") != start:
        errs.append(f"runtime.start_method {rt.get('start_method')!r} in {variant}, expected {start!r}")
    ft = variant in FT_VARIANTS
    if (rt.get("free_threaded"), rt.get("gil_enabled")) != (ft, not ft):
        errs.append(f"runtime free_threaded/gil_enabled {rt.get('free_threaded')}/{rt.get('gil_enabled')} "
                    f"in {variant}")  # fmt: skip
    if env is None:
        errs.append(f"results/env/{rec['host']}.json missing")
        return errs
    tool = env["tools"]["cpython_ft" if ft else "cpython"]
    if rt.get("version") != tool["version"]:
        errs.append(f"runtime.version {rt.get('version')!r} != env {tool['version']!r} (ACC-001)")
    if variant in SQLITE and p["sqlite_version"] != tool["sqlite_version"]:
        errs.append(f"sqlite_version {p['sqlite_version']!r} != env {tool['sqlite_version']!r} (ACC-001)")
    return errs


def check_results(paths: list[Path], args: argparse.Namespace) -> int:
    """Mode 2: completeness (ACC-002), params values (ACC-008, ACC-001), launcher contract failures (ACC-013)."""
    from check_results import result_files

    files = result_files(paths)
    records: list[tuple[str, dict[str, Any]]] = []
    for f in files:
        stamp = f.name.split("-", 1)[0]
        for line in f.read_text().splitlines():
            rec = json.loads(line)
            if rec.get("lang") == "python":
                records.append((stamp, rec))

    # RM 12.1: per configuration and size only the newest batch counts (M2 belongs to the M1 configuration).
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
    envs = {h: env_of(h) for h in set(HOST_OF_RUN.values())}
    param_errs: list[str] = []
    by_status: Counter[str] = Counter()
    failed_reasons: Counter[str] = Counter()
    contract: Counter[str] = Counter()
    for rec in kept:
        p = rec["params"]
        by_status[rec["status"]] += 1
        if rec["status"] == "failed":
            reason = rec["reason"] or ""
            failed_reasons[reason[:120]] += 1
            if CONTRACT_FAILURES.match(reason):
                contract[reason[:120]] += 1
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
            for e in params_problems(rec, envs):
                param_errs.append(f"{rec['host_run']}/{rec['measurement']}/{rec['variant']}/{rec['lib']}/{rec['size']}"
                                  f"-r{rec['ratio']}-c{rec['shard_chars']}/run {rec['run']}/{rec['metric']}: {e}")  # fmt: skip

    def wanted(values: list[str] | None, default: tuple[Any, ...]) -> tuple[Any, ...]:
        return tuple(v for v in default if values is None or str(v) in values)

    host_runs = wanted(args.host_runs, HOST_RUNS)
    cells = complete = 0
    status: Counter[str] = Counter()
    missing: dict[tuple[Any, ...], list[str]] = defaultdict(list)
    expected_ok: set[tuple[Any, ...]] = set()
    for meas, variants, libs, sizes, ratios, widths, series_list, required, _ in ROWS:
        if args.measurements and meas not in args.measurements:
            continue
        sizes = wanted(args.sizes, ALL if args.any_size else sizes)
        ratios, widths = wanted(args.ratios, ratios), wanted(args.widths, widths)
        for hr, v, lib, ratio, width, size, s in product(host_runs, variants, libs, ratios, widths, sizes, series_list):
            items = required(v, s)
            for run in range(1, runs_of(size) + 1):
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
            extra[(key[0], key[1], key[2], key[3], key[6])] += 1
    for group, examples in sorted(missing.items(), key=str):
        print(f"missing {'/'.join(map(str, group))}: {len(examples)} incomplete cells, e.g. {examples[0]}")
    for e in param_errs[:50]:
        print(f"params {e}")
    if len(param_errs) > 50:
        print(f"params ... {len(param_errs) - 50} more")
    for group, n in sorted(extra.items(), key=str):
        if args.measurements and group[1] not in args.measurements:
            continue
        print(f"info: {n} ok records outside the selected RM 13 cells: {'/'.join(map(str, group))}")
    for reason, n in failed_reasons.most_common():
        print(f"failed {n}: {reason}")
    incomplete = cells - complete
    n_contract = sum(contract.values())
    print(f"check_matrix results: {len(files)} files, {len(kept)} python records ({dropped} superseded by newer "
          f"batches; by status {dict(by_status)}); {cells} expected cells, {complete} complete, {incomplete} "
          f"incomplete; covered metrics {dict(status)}; {len(param_errs)} params problems; {n_contract} failed "
          f"records caused by the launcher contract (ACC-013)")  # fmt: skip
    return 1 if incomplete or param_errs or n_contract else 0


# -- mode 3 -------------------------------------------------------------------------------------------------------


def check_env() -> int:
    """Mode 3 (ACC-001): interpreter, package and SQLite versions identical in every results/env/<host>.json."""
    hosts = list(dict.fromkeys(HOST_OF_RUN.values()))
    facts: dict[str, dict[str, Any]] = {}
    allowed: dict[str, set[str]] = {}  # fact key -> hosts whose differing value is an approved compare-only override
    for host in hosts:
        env = env_of(host)
        if env is None:
            print(f"results/env/{host}.json missing")
            return 1
        facts[host] = {
            "version_check": env["version_check"],
            "pins": {k: env["pins"][k] for k in ("uv", "cpython", "cpython_ft")},
            **{f"{b}.{k}": env["tools"][b][k] for b in ("cpython", "cpython_ft")
               for k in ("version", "build", "compiler", "free_threaded", "gil_enabled", "sqlite_version", "packages")},
            "uv.lock": env["lock_files_sha256"]["python/uv.lock"],
            "overrides": env["overrides"],
        }  # fmt: skip
        for o in env.get("compare_overrides", []):
            key = COMPARE_ONLY.get(o["item"])
            if key is not None and facts[host].get(key) == o["actual"]:
                allowed.setdefault(key, set()).add(host)
    problems = 0
    ref = facts[hosts[0]]
    for key in ref:
        values = {h: json.dumps(facts[h][key], sort_keys=True) for h in hosts}
        same = len(set(values.values())) == 1
        # An approved compare-only override (README 3) covers the value of its host; the others must still agree.
        rest = {v for h, v in values.items() if h not in allowed.get(key, set())}
        override = not same and len(rest) <= 1
        problems += not same and not override
        word = "same" if same else "OVERRIDE" if override else "DIFF"
        shown = values[hosts[0]] if same else values
        print(f"{word} {key}: {shown if len(str(shown)) < 200 else str(shown)[:200] + ' ...'}")
    print(f"check_matrix env: {len(hosts)} hosts ({', '.join(hosts)}), {problems} differences")
    return 1 if problems else 0


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    b = sub.add_parser("batches", help="mode 1: batch files against RM 13")
    b.add_argument("dir", nargs="?", type=Path, default=HERE)
    r = sub.add_parser("results", help="mode 2: completeness (ACC-002) and params values (ACC-008)")
    r.add_argument("paths", nargs="+", type=Path)
    r.add_argument("--host-runs", nargs="+", choices=HOST_RUNS)
    r.add_argument("--sizes", nargs="+", choices=ALL)
    r.add_argument("--any-size", action="store_true", help="expand every row at the selected sizes (smoke, probe)")
    r.add_argument("--ratios", nargs="+", choices=[str(x) for x in RATIOS])
    r.add_argument("--widths", nargs="+", choices=["2", "3"])
    r.add_argument("--measurements", nargs="+", choices=sorted({row[0] for row in ROWS}))
    sub.add_parser("env", help="mode 3: versions identical on all hosts (ACC-001)")
    args = parser.parse_args()
    if args.mode == "batches":
        return check_batches(args.dir)
    if args.mode == "env":
        return check_env()
    return check_results(args.paths, args)


if __name__ == "__main__":
    sys.exit(main())
