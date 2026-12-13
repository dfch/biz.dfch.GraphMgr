"""Result record checker for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-016, ACC-013).

Validates result files (``results/<lang>/<host-run>/<batch>.jsonl``) against ``results/schema.json`` (JSON Schema
draft 2020-12, reference validator ``jsonschema``) and against the rules of README section 12 that a schema cannot
express: key order of the record and of ``params``; ``host`` matching ``host_run``; variant and ``lib`` names per
``lang`` (12.3); the metric vocabulary per measurement and the unit per metric (12.2); metric ``run`` only on
non-``ok`` records; ``job_id`` present except on ``skipped`` records; the keys of ``params.runtime`` per ``lang``
(section 11; M0 uses the Python keys); ``params.sqlite_version`` set on ``ok`` records of the SQLite variants and
``null`` elsewhere (section 8); M2 records only from an M1 ``warm`` job (section 10: cache ``warm`` and an M1 record
of the same job in the same file); no duplicate cells within a file; file name ``<yyyyMMddTHHmmssZ>-<label>.jsonl``
and ``lang``/``host_run`` matching the directory. The completeness check
against the expected-record matrix (section 13) belongs to FEAT feat-4-spike-cmp.

Run with the pinned CPython (GIL environment, which has ``jsonschema``):

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/check_results.py PATH...

PATH is a result file or a directory (searched recursively for ``*.jsonl``, skipping ``logs/`` and ``hashes/``).
Exit code 0 if every record passes. The launcher uses ``RecordChecker`` to validate records before writing them.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import jsonschema

# isort: split
from common import HOST_OF_RUN

PERF = Path(__file__).resolve().parent.parent
SCHEMA = PERF / "results" / "schema.json"

KEYS = [
    "lang", "variant", "lib", "host", "host_run", "measurement", "metric", "size", "ratio", "shard_chars",
    "value", "unit", "run", "status", "reason", "timestamp", "params",
]  # fmt: skip
PARAM_KEYS = [
    "job_id", "cache", "changes", "fsync", "kind", "query", "threads", "workers", "gc", "parser", "runtime", "seed",
    "sqlite_version", "limit_bytes", "peak_pss_bytes", "peak_rss_bytes", "peak_hwm_bytes", "machine_load",
    "cached_share", "bench_commit", "override",
]  # fmt: skip
SQLITE = ["sqlite-mem", "sqlite-file"]
VARIANTS = {
    "csharp": ["st", "par", "par-sgc", *SQLITE],
    "python": ["cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp", "cpython-st-slots", "cpython-st-json"]
    + SQLITE,
    "shared": ["git"],
}
# M0 (infrastructure tests only, README 12.1): the trivial benchmark of scripts/trivial_bench.py.
M0_VARIANT = re.compile(r"^trivial(-[a-z0-9]+)*$")
LIBS = {
    "csharp": ["none", "jsonschema-net", "njsonschema", "fsw"],
    "python": ["none", "jsonschema", "fastjsonschema", "jsonschema-rs", "watchdog", "inotify-simple"],
    "shared": ["none"],
}
LAT = r"_(p50|p95|p99|count)"
METRICS = {
    "M0": r"t1|entities",
    "M1": r"t1|parse_phase|index_phase|load_phase|entities|worker_parse_sum",
    "M1b": r"t1|load_phase|validate_sum|schema_prepare|convert_sum|entities_validated",
    "M2": r"rss|managed_heap|post_load_gc",
    "M3": rf"write{LAT}",
    "M4": rf"(stat_sweep|hash_one){LAT}|shard_files|hash_sweep|hash_bytes",
    "M4b": rf"reload{LAT}",
    "M4c": rf"(notify|notify_reload){LAT}",
    "M5": rf"query{LAT}|visited_sum",
    "M6": rf"query{LAT}|visited_sum|build|rss_delta|file_size",
    "M6d": r"t1|load_phase|rss|file_size",
    "M6w": rf"(row_update|shard_read|shard_write|total){LAT}",
    "M6c": r"t1|open|stat_sweep|apply|changed_shards",
    "M6c-o": r"t1|read_rows|stat_sweep|apply|changed_shards",
    "M7": r"init_add|init_commit|status_clean|baseline_bytes|status|add|commit|git_bytes_delta|gc|gc_bytes",
}
# README section 11: keys of params.runtime per lang; M0 (trivial_bench.py) records the Python keys.
RUNTIME_KEYS = {
    "csharp": {
        "runtime_version", "gc_server", "gc_concurrent", "tiered_compilation", "tiered_pgo", "ready_to_run",
        "processor_count", "gc_no_affinitize",
    },
    "python": {"version", "free_threaded", "gil_enabled", "gc_policy", "gc_threshold", "start_method"},
    "shared": {"git_version", "git_config"},
}  # fmt: skip
M2_IDENTITY = ("lang", "variant", "lib", "host_run", "size", "ratio", "shard_chars", "run")
METRIC_RE = {m: re.compile(rf"^(?:{v}|run)$") for m, v in METRICS.items()}
COUNT = re.compile(r"^(.*_count|entities|entities_validated|shard_files|visited_sum|changed_shards)$")
BYTES = re.compile(r"^(rss|managed_heap|rss_delta|file_size|hash_bytes|baseline_bytes|git_bytes_delta|gc_bytes)$")
FILE_NAME = re.compile(r"^[0-9]{8}T[0-9]{6}Z-[a-z0-9]+(-[a-z0-9]+)*\.jsonl$")
CELL = ("lang", "variant", "lib", "host_run", "measurement", "metric", "size", "ratio", "shard_chars", "run")
SERIES = ("cache", "changes", "fsync", "kind", "query")


def unit_of(metric: str) -> str:
    """The unit a metric must have (README 12.2)."""
    if COUNT.match(metric):
        return "count"
    if BYTES.match(metric):
        return "bytes"
    return "ms"


class RecordChecker:
    """Checks single records (schema plus the section 12 rules)."""

    def __init__(self, schema_path: Path = SCHEMA) -> None:
        schema = json.loads(schema_path.read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        self.validator = jsonschema.Draft202012Validator(schema)

    def errors(self, rec: Any) -> list[str]:
        """All problems of one parsed record; [] if it is valid."""
        errs = [f"schema: {e.json_path}: {e.message}" for e in self.validator.iter_errors(rec)]
        if errs or not isinstance(rec, dict):
            return errs
        if list(rec) != KEYS:
            errs.append(f"key order {list(rec)}")
        if list(rec["params"]) != PARAM_KEYS:
            errs.append(f"params key order {list(rec['params'])}")
        if HOST_OF_RUN[rec["host_run"]] != rec["host"]:
            errs.append(f"host {rec['host']} does not match host_run {rec['host_run']}")
        lang, variant, meas = rec["lang"], rec["variant"], rec["measurement"]
        if meas == "M0":
            if lang != "shared" or not M0_VARIANT.match(variant) or rec["lib"] != "none":
                errs.append("M0 needs lang shared, variant trivial[-<mode>], lib none")
        else:
            if variant not in VARIANTS[lang]:
                errs.append(f"variant {variant} not in the naming scheme of {lang}")
            if rec["lib"] not in LIBS[lang]:
                errs.append(f"lib {rec['lib']} not in the naming scheme of {lang}")
        metric = rec["metric"]
        if not METRIC_RE[meas].match(metric):
            errs.append(f"metric {metric} not in the vocabulary of {meas}")
        if metric == "run" and rec["status"] == "ok":
            errs.append("metric run is only for stopped, skipped and failed records")
        if rec["status"] == "ok" and rec["unit"] != unit_of(metric):
            errs.append(f"unit {rec['unit']} for metric {metric}, expected {unit_of(metric)}")
        params = rec["params"]
        if params["job_id"] is None and rec["status"] != "skipped":
            errs.append("job_id is null on a record that is not skipped")
        runtime = params["runtime"]
        if runtime is not None:
            want = RUNTIME_KEYS["python" if meas == "M0" else lang]
            if set(runtime) != want:
                errs.append(f"params.runtime keys {sorted(runtime)} != section 11 keys of {lang}: {sorted(want)}")
        if variant in SQLITE:
            if rec["status"] == "ok" and params["sqlite_version"] is None:
                errs.append(f"params.sqlite_version is null on an ok record of {variant}")
        elif params["sqlite_version"] is not None:
            errs.append(f"params.sqlite_version set on variant {variant}, which uses no SQLite")
        if meas == "M2" and params["cache"] != "warm":
            errs.append(f"M2 record with cache {params['cache']!r}: M2 is measured in the M1 warm job")
        return errs


def result_files(paths: list[Path]) -> list[Path]:
    """Result files below the given paths (logs/ and hashes/ skipped)."""
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(f for f in sorted(p.rglob("*.jsonl")) if not {"logs", "hashes"} & set(f.parts))
        else:
            files.append(p)
    return files


def check_file(checker: RecordChecker, path: Path) -> tuple[int, list[str]]:
    """(records, problems) of one result file."""
    problems: list[str] = []
    if not FILE_NAME.match(path.name):
        problems.append(f"{path}: file name is not <yyyyMMddTHHmmssZ>-<label>.jsonl")
    parts = path.resolve().parts
    where = None
    if len(parts) >= 4 and parts[-4] == "results":
        where = (parts[-3], parts[-2])
    seen: set[tuple[Any, ...]] = set()
    m1_jobs: dict[Any, tuple[Any, ...]] = {}  # job_id -> identity of an M1 record of that job
    m2: list[tuple[int, dict[str, Any]]] = []
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        problems.append(f"{path}: last line has no newline")
    lines = raw.decode("ascii", errors="replace").splitlines()
    for no, line in enumerate(lines, 1):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"{path}:{no}: not JSON: {e}")
            continue
        if line != json.dumps(rec, separators=(",", ":")):
            problems.append(f"{path}:{no}: not a compact JSON line")
        for err in checker.errors(rec):
            problems.append(f"{path}:{no}: {err}")
        if not isinstance(rec, dict) or "params" not in rec or not isinstance(rec["params"], dict):
            continue
        if where and (rec.get("lang"), rec.get("host_run")) != where:
            problems.append(f"{path}:{no}: lang/host_run {rec.get('lang')}/{rec.get('host_run')} != directory {where}")
        cell = tuple(rec.get(k) for k in CELL) + tuple(rec["params"].get(k) for k in SERIES)
        if cell in seen:
            problems.append(f"{path}:{no}: duplicate cell {cell}")
        seen.add(cell)
        job_id = rec["params"].get("job_id")
        if rec.get("measurement") == "M1" and rec["params"].get("cache") == "warm" and job_id is not None:
            m1_jobs[job_id] = tuple(rec.get(k) for k in M2_IDENTITY)
        elif rec.get("measurement") == "M2" and job_id is not None:
            m2.append((no, rec))
    for no, rec in m2:
        if m1_jobs.get(rec["params"]["job_id"]) != tuple(rec.get(k) for k in M2_IDENTITY):
            problems.append(f"{path}:{no}: M2 record without an M1 warm record of the same job and cell in this file")
    return len(lines), problems


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    checker = RecordChecker()
    files = result_files(args.paths)
    total = bad = 0
    status: dict[str, int] = {}
    for f in files:
        n, problems = check_file(checker, f)
        total += n
        for line in f.read_text().splitlines():
            try:
                s = json.loads(line).get("status", "?")
            except (json.JSONDecodeError, AttributeError):
                s = "?"
            status[s] = status.get(s, 0) + 1
        for p in problems:
            print(p)
        bad += len(problems)
        print(f"{'ok  ' if not problems else 'FAIL'} {f} ({n} records)")
    counts = ", ".join(f"{k} {v}" for k, v in sorted(status.items()))
    print(f"check_results: {len(files)} files, {total} records ({counts}), {bad} problems")
    return 0 if files and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
