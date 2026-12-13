"""Benchmark stub for the launcher's negative tests (FEAT feat-3-spike-base, Phase 170: E1, E2, G2).

Never used for measured runs. The launcher runs it instead of the real benchmark of every job (``launcher.py
--test-command spike/perf/scripts/test_bench.py``), with ``batches/launcher-negative-test.json``. It follows the
benchmark side of the launcher contract (README 9.3) and writes records with the Python runtime keys of section 11:

- ``M1``: reads every shard of ``data_dir`` once (setup load), signals ready, writes ``t1`` and ``entities``, and
  also the M2 records ``rss`` and ``post_load_gc`` in every job (README 10: M2 belongs to the M1 ``warm`` job; in a
  ``cold`` job the launcher must reject them, so that job is ``failed``).
- ``prep-cache`` (README 9.6): creates the SQLite database at ``cache_db`` in WAL mode with the shared schema and the
  ``shard`` table filled from the stat of the dataset's shards. With ``shard_chars`` 3 it checkpoints
  (``PRAGMA wal_checkpoint(TRUNCATE)``) and closes the connection; with ``shard_chars`` 2 it exits with the
  connection open (``os._exit(0)``), so a non-empty ``-wal`` file is left and the launcher must reject the cache.
- ``M6c``: checks that ``cache_db`` exists, signals ready and writes ``t1``, ``open``, ``stat_sweep``, ``apply`` and
  ``changed_shards`` (dummy values) with ``params.sqlite_version``.

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/test_bench.py run <job.json>

Standard library only.
"""

import gc
import json
import os
import sqlite3
import sys
import sysconfig
import time
from pathlib import Path
from typing import Any

from common import utc_now


def ready() -> int:
    """Write the ready line; return t_ready_ns."""
    t = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    os.write(int(os.environ["GRAPHMGR_SPIKE_READY_FD"]), f"ready {t}\n".encode("ascii"))
    return t


def record(job: dict[str, Any], measurement: str, metric: str, value: float, unit: str) -> dict[str, Any]:
    """An ok record of section 12.1; launcher fields are left null."""
    sqlite_version = sqlite3.sqlite_version if job["variant"] in ("sqlite-mem", "sqlite-file") else None
    return {
        "lang": job["lang"],
        "variant": job["variant"],
        "lib": job["lib"],
        "host": job["host"],
        "host_run": job["host_run"],
        "measurement": measurement,
        "metric": metric,
        "size": job["size"],
        "ratio": job["ratio"],
        "shard_chars": job["shard_chars"],
        "value": value,
        "unit": unit,
        "run": job["run"],
        "status": "ok",
        "reason": None,
        "timestamp": utc_now(),
        "params": {
            "job_id": job["job_id"],
            "cache": job["series"].get("cache"),
            "changes": job["series"].get("changes"),
            "fsync": None,
            "kind": None,
            "query": None,
            "threads": 1,
            "workers": 0,
            "gc": "disable-during-load",
            "parser": "json",
            "runtime": {
                "version": sys.version.split()[0],
                "free_threaded": sysconfig.get_config_var("Py_GIL_DISABLED") == 1,
                "gil_enabled": sys._is_gil_enabled(),
                "gc_policy": "disable-during-load,collect-freeze-after-ready",
                "gc_threshold": list(gc.get_threshold()),
                "start_method": None,
            },
            "seed": job["seed"],
            "sqlite_version": sqlite_version,
            "limit_bytes": None,
            "peak_pss_bytes": None,
            "peak_rss_bytes": None,
            "peak_hwm_bytes": None,
            "machine_load": None,
            "cached_share": None,
            "bench_commit": None,
            "override": None,
        },
    }


def write(job: dict[str, Any], recs: list[dict[str, Any]]) -> None:
    """Append records to records_path."""
    with open(job["records_path"], "a") as fh:
        fh.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in recs)


def prep_cache(job: dict[str, Any]) -> int:
    """README 9.6 preparation job: build cache_db; checkpoint only at shard_chars 3."""
    perf = Path(job["spike_perf_dir"])
    data = Path(job["data_dir"])
    conn = sqlite3.connect(job["cache_db"])
    conn.executescript((perf / "sql/pragmas.sql").read_text())
    conn.executescript((perf / "sql/schema.sql").read_text())
    insert = (perf / "sql/insert_shard.sql").read_text()
    with conn:
        for sub in ("nodes", "edges"):
            for f in sorted((data / sub).glob("*.jsonl")):
                st = f.stat()
                conn.execute(insert, {"path": f"{sub}/{f.name}", "size": st.st_size, "mtime_ns": st.st_mtime_ns})
    if job["shard_chars"] == 2:
        os._exit(0)  # deliberately no checkpoint and no close: the -wal file keeps the committed rows
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    conn.close()
    return 0


def main() -> int:
    """Entry point: ``test_bench.py run <job.json>``."""
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        print("usage: test_bench.py run <job.json>", file=sys.stderr)
        return 2
    job = json.loads(Path(sys.argv[2]).read_text())
    t0 = int(os.environ["GRAPHMGR_SPIKE_T0_NS"])
    meas = job["measurement"]
    if meas == "prep-cache":
        return prep_cache(job)
    if meas == "M1":
        lines = 0
        for sub in ("nodes", "edges"):
            for f in sorted((Path(job["data_dir"]) / sub).glob("*.jsonl")):
                lines += f.read_bytes().count(b"\n")
        t1 = round((ready() - t0) / 1e6, 3)
        rss = int(Path("/proc/self/status").read_text().split("VmRSS:")[1].split()[0]) * 1024
        write(
            job,
            [
                record(job, "M1", "t1", t1, "ms"),
                record(job, "M1", "entities", lines, "count"),
                record(job, "M2", "rss", rss, "bytes"),
                record(job, "M2", "post_load_gc", 0.0, "ms"),
            ],
        )
        return 0
    if meas == "M6c":
        if not Path(job["cache_db"]).is_file():
            print("cache_db missing", file=sys.stderr)
            return 2
        t1 = round((ready() - t0) / 1e6, 3)
        recs = [record(job, "M6c", "t1", t1, "ms")]
        recs += [record(job, "M6c", m, 0.0, "ms") for m in ("open", "stat_sweep", "apply")]
        recs.append(record(job, "M6c", "changed_shards", job["series"]["changes"], "count"))
        write(job, recs)
        return 0
    print(f"test_bench: measurement {meas} not supported", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
