"""Trivial benchmark M0 for infrastructure tests (FEAT feat-3-spike-base, ACC-006, ACC-013, ACC-015).

Follows the benchmark side of the launcher contract (README section 9.3): reads the job file given as the last
argument, signals ``ready <t_ready_ns>`` on ``GRAPHMGR_SPIKE_READY_FD``, computes T1 from ``GRAPHMGR_SPIKE_T0_NS``
and appends its records to ``records_path``. Started by the launcher only:

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/trivial_bench.py run <job.json>

``lang`` is ``shared``, ``measurement`` ``M0``, ``lib`` ``none``. The variant selects the behaviour:

- ``trivial``: reads every shard of ``data_dir`` once, counts the lines (setup load), signals ready, checks the
  count against ``expected/counts.json`` (``failed`` and exit 3 on a mismatch) and writes ``t1`` and ``entities``.
- ``trivial-alloc``: signals ready, then allocates without bound (watchdog test).
- ``trivial-hang``: signals ready, then sleeps (time cap test).
- ``trivial-crash``: signals ready, then raises (exit code 1); ``trivial-abort``: ``os.abort()`` (SIGABRT).
- ``trivial-noready``: exits 0 without ready signal.
- ``trivial-fail``: signals ready, writes a ``failed`` record and exits 3 (benchmark-detected failure).

Standard library only.
"""

import datetime
import gc
import json
import os
import sys
import sysconfig
import time
from pathlib import Path
from typing import Any

T_START_NS = time.clock_gettime_ns(time.CLOCK_MONOTONIC)


def ready() -> int:
    """Write the ready line; return t_ready_ns."""
    t = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    os.write(int(os.environ["GRAPHMGR_SPIKE_READY_FD"]), f"ready {t}\n".encode("ascii"))
    return t


def record(job: dict[str, Any], metric: str, value: float | None, unit: str | None, status: str, reason: str | None):
    """A record of section 12.1; launcher fields are left null."""
    series = job["series"]
    return {
        "lang": job["lang"],
        "variant": job["variant"],
        "lib": job["lib"],
        "host": job["host"],
        "host_run": job["host_run"],
        "measurement": job["measurement"],
        "metric": metric,
        "size": job["size"],
        "ratio": job["ratio"],
        "shard_chars": job["shard_chars"],
        "value": value,
        "unit": unit,
        "run": job["run"],
        "status": status,
        "reason": reason,
        "timestamp": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        "params": {
            "job_id": job["job_id"],
            "cache": series.get("cache"),
            "changes": series.get("changes"),
            "fsync": None,
            "kind": None,
            "query": None,
            "threads": 1,
            "workers": 0,
            "gc": "none",
            "parser": None,
            "runtime": {
                "version": sys.version.split()[0],
                "free_threaded": sysconfig.get_config_var("Py_GIL_DISABLED") == 1,
                "gil_enabled": sys._is_gil_enabled(),
                "gc_policy": "default",
                "gc_threshold": list(gc.get_threshold()),
                "start_method": None,
            },
            "seed": job["seed"],
            "sqlite_version": None,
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


def main() -> int:
    """Entry point: ``trivial_bench.py run <job.json>``."""
    if len(sys.argv) != 3 or sys.argv[1] != "run":
        print("usage: trivial_bench.py run <job.json>", file=sys.stderr)
        return 2
    job = json.loads(Path(sys.argv[2]).read_text())
    t0 = int(os.environ["GRAPHMGR_SPIKE_T0_NS"])
    mode = job["variant"]
    if mode == "trivial-noready":
        return 0
    if mode == "trivial":
        data = Path(job["data_dir"])
        lines = 0
        for sub in ("nodes", "edges"):
            for f in sorted((data / sub).glob("*.jsonl")):
                with open(f, "rb") as fh:
                    lines += sum(chunk.count(b"\n") for chunk in iter(lambda fh=fh: fh.read(1 << 20), b""))
        t_ready = ready()
        expected = json.loads((Path(job["dataset_dir"]) / "expected" / "counts.json").read_text())
        if lines != expected["entities"]:
            write(
                job, [record(job, "entities", None, None, "failed", f"count check: {lines} != {expected['entities']}")]
            )
            return 3
        t1 = round((t_ready - t0) / 1e6, 3)
        write(job, [record(job, "t1", t1, "ms", "ok", None), record(job, "entities", lines, "count", "ok", None)])
        print(f"t1 {t1} ms (interpreter start to ready {round((t_ready - T_START_NS) / 1e6, 3)} ms)", file=sys.stderr)
        return 0
    ready()
    if mode == "trivial-alloc":
        keep = []
        while True:
            keep.append(b"\x01" * (16 << 20))
            time.sleep(0.02)
    if mode == "trivial-hang":
        while True:
            time.sleep(60)
    if mode == "trivial-crash":
        raise RuntimeError("trivial-crash: deliberate crash")
    if mode == "trivial-abort":
        os.abort()
    if mode == "trivial-fail":
        write(job, [record(job, "run", None, None, "failed", "trivial-fail: deliberate benchmark-detected failure")])
        return 3
    print(f"unknown variant {mode}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
