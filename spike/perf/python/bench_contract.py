"""Process contract of the Python benchmark (FEAT feat-2-spike-py, Task 100.110, ACC-012; spike/perf/README.md 9.3).

Shared by every measurement module:

- ``Job``: the job file of README 9.3, read completely (exactly the launcher's keys, typed).
- ``check_gil``: the start-up assertion of the variant's build and GIL state.
- ``Bench``: the per-process context: the ready signal (exactly once, one ``CLOCK_MONOTONIC`` read, ``os.write`` to
  ``GRAPHMGR_SPIKE_READY_FD``), ``t1`` from that same read (only for the measurements of README 12.2), and the
  records of README 12.1 with the identity and series fields copied from the job and the launcher fields left null.
- ``CheckFailed``: raised by a measurement for a failure it detects; the runner writes the ``failed`` record and
  exits 3.

Only standard modules that every variant needs at start-up are imported at the top level (``json`` reads the job
file; orjson imports it too), not ``dataclasses``, ``pathlib`` or ``typing`` (about 20 ms together, part of T1). The
modules used only to write records (``datetime``, ``gc``, ``sysconfig``, ``sqlite3``) are imported when the first
record is built, which is after every timed region. Paths are plain strings.
"""

import json
import os
import sys
import time

LANG = "python"
# README 12.3: the Python variants; the free-threaded ones run on CPython 3.14t (README 9.3 command table).
VARIANTS = (
    "cpython-st",
    "cpython-pp",
    "cpython-ft-st",
    "cpython-ft-tp",
    "cpython-st-slots",
    "cpython-st-json",
    "sqlite-mem",
    "sqlite-file",
)
FREE_THREADED_VARIANTS = ("cpython-ft-st", "cpython-ft-tp")
SQLITE_VARIANTS = ("sqlite-mem", "sqlite-file")
# Variants that parse and serialize with the stdlib json module (README 3, 12.3); all others use orjson.
JSON_VARIANTS = ("cpython-ft-st", "cpython-ft-tp", "cpython-st-json")
# README 12.2: the measurements that write the metric t1.
T1_MEASUREMENTS = ("M1", "M1b", "M6d", "M6c", "M6c-o")
# README 9.6: the preparation job (no ready signal, no records).
PREP_CACHE = "prep-cache"
# README 11 and Design Notes "GC policy".
GC = "disable-during-load"
GC_POLICY = "disable-during-load,collect-freeze-after-ready"
# README 9.3: the keys of the job file, in the launcher's order.
JOB_KEYS = (
    "job_id",
    "lang",
    "variant",
    "lib",
    "measurement",
    "host",
    "host_run",
    "size",
    "ratio",
    "shard_chars",
    "run",
    "series",
    "parallelism",
    "seed",
    "dataset_dir",
    "data_dir",
    "work_dir",
    "cache_db",
    "records_path",
    "spike_perf_dir",
)
SERIES_KEYS = ("cache", "changes")


class JobError(Exception):
    """The job file cannot be used (exit code 2; no record can be written reliably)."""


class CheckFailed(Exception):
    """A failure the benchmark detected (README 9.3 exit code 3, 9.4): one ``failed`` record, then exit 3.

    ``metric`` is ``run`` (covers the whole job) or the affected metric; ``series`` holds the in-process series
    values of the affected cell (``fsync``, ``kind``, ``query``) and, for M2, ``measurement``.
    """

    def __init__(self, reason: str, metric: str = "run", **series: object) -> None:
        super().__init__(reason)
        self.reason = reason
        self.metric = metric
        self.series = series


class Job:
    """The job file of README 9.3; every field is read (``series`` is split into ``cache`` and ``changes``).

    A plain class with ``__slots__`` instead of a dataclass: ``dataclasses`` imports ``inspect`` (about 12 ms, T1).
    """

    __slots__ = (*(k for k in JOB_KEYS if k != "series"), *SERIES_KEYS)
    job_id: str
    lang: str
    variant: str
    lib: str
    measurement: str
    host: str
    host_run: str
    size: str
    ratio: int
    shard_chars: int
    run: int
    cache: str | None
    changes: int | None
    parallelism: int
    seed: int
    dataset_dir: str
    data_dir: str
    work_dir: str
    cache_db: str | None
    records_path: str
    spike_perf_dir: str

    def __init__(self, raw: dict[str, object]) -> None:
        """Check the parsed job object (exactly the keys of README 9.3, with the expected types) and keep it."""
        if not isinstance(raw, dict):
            raise JobError("job file is not a JSON object")
        missing = [k for k in JOB_KEYS if k not in raw]
        unknown = sorted(set(raw) - set(JOB_KEYS))
        if missing or unknown:
            raise JobError(f"job keys: missing {missing}, unknown {unknown}")
        series = raw["series"]
        if not isinstance(series, dict) or set(series) != set(SERIES_KEYS):
            raise JobError(f"job series {series!r}: expected the keys {list(SERIES_KEYS)}")
        strings = ("job_id", "lang", "variant", "lib", "measurement", "host", "host_run", "size")
        ints = ("ratio", "shard_chars", "run", "parallelism", "seed")
        paths = ("dataset_dir", "data_dir", "work_dir", "records_path", "spike_perf_dir")
        bad = [k for k in strings + paths if not isinstance(raw[k], str)]
        bad += [k for k in ints if not isinstance(raw[k], int) or isinstance(raw[k], bool)]
        if raw["cache_db"] is not None and not isinstance(raw["cache_db"], str):
            bad.append("cache_db")
        if series["cache"] not in ("cold", "warm", None):
            bad.append("series.cache")
        if series["changes"] is not None and (not isinstance(series["changes"], int) or series["changes"] < 1):
            bad.append("series.changes")
        if bad:
            raise JobError(f"job fields with a wrong type or value: {bad}")
        if raw["lang"] != LANG:
            raise JobError(f"job lang {raw['lang']!r} is not {LANG!r}")
        if raw["variant"] not in VARIANTS:
            raise JobError(f"job variant {raw['variant']!r} is not a Python variant (README 12.3)")
        if raw["parallelism"] < 1:
            raise JobError(f"job parallelism {raw['parallelism']} < 1")
        for k in JOB_KEYS:
            if k != "series":
                setattr(self, k, raw[k])
        self.cache = series["cache"]
        self.changes = series["changes"]

    @property
    def free_threaded(self) -> bool:
        """The variant runs on the free-threaded build (CPython 3.14t)."""
        return self.variant in FREE_THREADED_VARIANTS

    @property
    def parser(self) -> str:
        """The parser and serializer of the variant (``params.parser``; M4 records override it with null)."""
        return "json" if self.variant in JSON_VARIANTS else "orjson"

    @property
    def threads(self) -> int:
        """``params.threads`` of the variant: ``P`` in the thread pool variant, else 1 (README 12.1, ACC-008)."""
        return self.parallelism if self.variant == "cpython-ft-tp" else 1

    @property
    def workers(self) -> int:
        """``params.workers`` of the variant: ``P`` in the process pool variant, else 0 (README 12.1, ACC-008)."""
        return self.parallelism if self.variant == "cpython-pp" else 0


def load_job(path: str) -> Job:
    """Read the job file given as the last argument (README 9.3)."""
    try:
        with open(path, "rb") as fh:
            raw = json.loads(fh.read())
    except (OSError, ValueError) as e:
        raise JobError(f"cannot read job file {path}: {e}") from e
    return Job(raw)


def check_gil(variant: str) -> str | None:
    """The start-up assertion of the variant's build and GIL state; the reason of a mismatch, else None.

    GIL variants need the GIL build with the GIL enabled; ``cpython-ft-*`` need the free-threaded build with the GIL
    disabled (README 3: it stays disabled after importing every package of the skeleton). The build is read from
    ``sys.abiflags`` (``t`` on the free-threaded build), which is cheap at start-up; ``params.runtime`` records
    ``free_threaded`` from ``sysconfig`` as README 11 defines it.
    """
    want_ft = variant in FREE_THREADED_VARIANTS
    is_ft = "t" in sys.abiflags
    gil = sys._is_gil_enabled()
    if is_ft == want_ft and gil != want_ft:
        return None
    return (
        f"gil check: variant {variant} needs free_threaded={want_ft}, gil_enabled={not want_ft}; "
        f"got free_threaded={is_ft}, gil_enabled={gil}"
    )


def vm_rss_bytes() -> int:
    """``VmRSS`` of this process from ``/proc/self/status``, in bytes (README 10, M2 and M6)."""
    with open("/proc/self/status", "rb") as fh:
        for line in fh:
            if line.startswith(b"VmRSS:"):
                kb, unit = line.split()[1:3]
                if unit != b"kB":
                    raise RuntimeError(f"unexpected VmRSS unit {unit!r}")
                return int(kb) * 1024
    raise RuntimeError("no VmRSS in /proc/self/status")


def ms(ns: int) -> float:
    """A duration in ns as ms with three decimals (README 9.1)."""
    return round(ns / 1e6, 3)


def _utc_now() -> str:
    """UTC timestamp yyyy-MM-ddTHH:mm:ss.fffZ (README 12.1, field ``timestamp``)."""
    import datetime

    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Bench:
    """Per-process context of one job: ready signal, ``t1`` and records (README 9.3, 12.1)."""

    def __init__(self, job: Job, t0_ns: int, ready_fd: int) -> None:
        self.job = job
        self.t0_ns = t0_ns
        self.ready_fd = ready_fd
        self.t_ready_ns: int | None = None
        self.failed_records = 0
        self.records_written = 0
        self._runtime: dict[str, object] | None = None
        self._sqlite_version: str | None = None

    # -- ready signal and t1 -------------------------------------------------------------------------------------

    def ready(self) -> int:
        """Signal ready exactly once: one clock read, written as ``ready <t_ready_ns>`` to the ready descriptor."""
        if self.t_ready_ns is not None:
            raise RuntimeError("ready signal already sent (README 9.3: exactly once)")
        t = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
        self.t_ready_ns = t
        os.write(self.ready_fd, f"ready {t}\n".encode("ascii"))
        return t

    def t1_ms(self) -> float:
        """T1 in ms from the same clock read as the ready line (README 9.3), for the measurements of README 12.2."""
        if self.job.measurement not in T1_MEASUREMENTS:
            raise RuntimeError(f"t1 is not a metric of {self.job.measurement} (README 12.2)")
        if self.t_ready_ns is None:
            raise RuntimeError("t1 before the ready signal")
        return round((self.t_ready_ns - self.t0_ns) / 1e6, 3)

    # -- records -------------------------------------------------------------------------------------------------

    def runtime(self) -> dict[str, object]:
        """``params.runtime``: exactly the six Python keys of README 11, read at run time."""
        if self._runtime is None:
            import gc
            import sysconfig

            self._runtime = {
                "version": sys.version.split()[0],
                "free_threaded": sysconfig.get_config_var("Py_GIL_DISABLED") == 1,
                "gil_enabled": sys._is_gil_enabled(),
                "gc_policy": GC_POLICY,
                "gc_threshold": list(gc.get_threshold()),
                "start_method": "forkserver" if self.job.variant == "cpython-pp" else None,
            }
        return self._runtime

    def sqlite_version(self) -> str | None:
        """``params.sqlite_version``: ``sqlite_version()`` in the SQLite variants, else null (README 8, 12.1)."""
        if self.job.variant not in SQLITE_VARIANTS:
            return None
        if self._sqlite_version is None:
            import sqlite3

            conn = sqlite3.connect(":memory:")
            try:
                self._sqlite_version = conn.execute("select sqlite_version()").fetchone()[0]
            finally:
                conn.close()
        return self._sqlite_version

    def record(
        self,
        metric: str,
        value: float | None,
        unit: str | None,
        *,
        status: str = "ok",
        reason: str | None = None,
        measurement: str | None = None,
        fsync: bool | None = None,
        kind: str | None = None,
        query: str | None = None,
        threads: int | None = None,
        workers: int | None = None,
        parser: str | None = "",
    ) -> dict[str, object]:
        """One record of README 12.1 in key order.

        Identity, process-level series and ``job_id`` come from the job; ``measurement`` defaults to the job's (M2
        records of the M1 warm job pass ``M2``). ``threads``, ``workers`` and ``parser`` default to the variant's
        values (``parser=None`` for M4). The launcher fields are left null (README 9.3 step 6).
        """
        job = self.job
        return {
            "lang": job.lang,
            "variant": job.variant,
            "lib": job.lib,
            "host": job.host,
            "host_run": job.host_run,
            "measurement": measurement or job.measurement,
            "metric": metric,
            "size": job.size,
            "ratio": job.ratio,
            "shard_chars": job.shard_chars,
            "value": value,
            "unit": unit,
            "run": job.run,
            "status": status,
            "reason": reason,
            "timestamp": _utc_now(),
            "params": {
                "job_id": job.job_id,
                "cache": job.cache,
                "changes": job.changes,
                "fsync": fsync,
                "kind": kind,
                "query": query,
                "threads": job.threads if threads is None else threads,
                "workers": job.workers if workers is None else workers,
                "gc": GC,
                "parser": job.parser if parser == "" else parser,
                "runtime": self.runtime(),
                "seed": job.seed,
                "sqlite_version": self.sqlite_version(),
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

    def latency(self, quantity: str, durations_ns: list[int], **series: object) -> list[dict[str, object]]:
        """The four records of a latency quantity (README 12.2): ``<q>_p50``, ``<q>_p95``, ``<q>_p99`` in ms and
        ``<q>_count``; nearest rank, the value at index ``ceil(q × n) - 1`` of the sorted durations (README 9.1).
        ``series`` holds the in-process series values and record overrides (``fsync``, ``kind``, ``parser``, ...).
        """
        if not durations_ns:
            raise ValueError(f"latency {quantity}: no operations")
        s = sorted(durations_ns)
        n = len(s)
        records = [self.record(f"{quantity}_p{q}", ms(s[-(-q * n // 100) - 1]), "ms", **series) for q in (50, 95, 99)]
        records.append(self.record(f"{quantity}_count", n, "count", **series))
        return records

    def failed(self, reason: str, metric: str = "run", **series: object) -> dict[str, object]:
        """A benchmark-written ``failed`` record (README 9.3 exit code 3, 9.4)."""
        return self.record(metric, None, None, status="failed", reason=reason, **series)

    def write(self, *records: dict[str, object]) -> None:
        """Append records to ``records_path``, one compact JSON line each (README 9.3)."""
        lines = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records)
        with open(self.job.records_path, "a") as fh:
            fh.write(lines)
        self.records_written += len(records)
        self.failed_records += sum(1 for r in records if r["status"] == "failed")
