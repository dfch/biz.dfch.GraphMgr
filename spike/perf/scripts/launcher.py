"""Launcher for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-018, REQ-020, README section 9).

Runs every job of a batch file (README 9.3) in a new process: records the machine load, prepares the work
directory (run copy with hard links, M3 fsync copy, M6c changes, cache copy), evicts or pre-reads the data files and
measures their cached share (REQ-009), writes the job file, computes the job's memory limit, records ``t0_ns``
(``CLOCK_MONOTONIC``) immediately before starting the benchmark with ``oom_score_adj`` 1000 (inherited by its
children), ``GRAPHMGR_SPIKE_T0_NS`` and ``GRAPHMGR_SPIKE_READY_FD`` (write end of a pipe), watches the process tree
with the memory watchdog every 100 ms (REQ-008), receives the ready signal, enforces the time cap, and after exit
fills the launcher fields into the benchmark's records, validates them (``results/schema.json``) and appends them to
the batch result file, or writes the ``stopped`` / ``failed`` record itself; then applies the stop policy
(``skipped`` records, REQ-018) and keeps a short log per job. A job whose preparation fails (missing dataset, run copy, M6c change, prepared cache) gets one
``failed`` record, and the batch goes on.

Normally started by ``scripts/remote_run.py`` (which holds the per-host lock and runs the pre-flight checks).
Direct use, after ``source spike/perf/scripts/spike_env.sh``:

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/launcher.py BATCH.json [options]

Test options (never used for measured runs): ``--cap-seconds`` (default 1800), ``--limit-bytes`` (default: per
job, the available memory at job start minus 5 % of RAM), ``--simulate-low-after S`` (the watchdog's system check
fires S seconds after each job start), ``--dataset-root`` (default ``$GRAPHMGR_SPIKE_DATA``), ``--test-command``
(run this script instead of the benchmark of every job and preparation job, e.g. ``scripts/test_bench.py``).

Writes ``<results-dir>/<lang>/<host_run>/<yyyyMMddTHHmmssZ>-<label>.jsonl`` and ``.../logs/<batch>/<job_id>.log``
(``--results-dir`` defaults to ``spike/perf/results``). Exit code 0 when the batch ran to the end (whatever the
job outcomes), 2 on a usage or setup error. Standard library plus ``jsonschema`` (record validation).
"""

import argparse
import ctypes
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from check_results import KEYS, PARAM_KEYS, RecordChecker
from common import HOST_OF_RUN, SEED, batch_stamp, utc_now
from evict import cached_share, data_files, evict, preread
from memwatch import POLL_S, MemWatch, default_limit

PERF = Path(__file__).resolve().parent.parent
SIZES = ["s10k", "s100k", "s1m", "s12m"]
CAP_SECONDS = 1800
WRITING = {"M3", "M4b", "M4c", "M6w", "M6c", "M6c-o"}
CACHE_JOBS = {"M6c", "M6c-o"}
SERIES_KEYS = ("cache", "changes")
CACHE_ORDER = {"cold": 0, "warm": 1, None: 2}
LABEL = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
PR_SET_CHILD_SUBREAPER = 36


def mono_ns() -> int:
    """CLOCK_MONOTONIC in ns (the clock the benchmarks use for the ready signal)."""
    return time.clock_gettime_ns(time.CLOCK_MONOTONIC)


def machine_load() -> dict[str, float]:
    """/proc/loadavg as {load1, load5, load15}."""
    parts = Path("/proc/loadavg").read_text().split()
    return {"load1": float(parts[0]), "load5": float(parts[1]), "load15": float(parts[2])}


def sig_name(num: int) -> str:
    """Signal name, e.g. SIGKILL (or SIG<n> for numbers without a name)."""
    try:
        return signal.Signals(num).name
    except ValueError:
        return f"SIG{num}"


def set_oom_score_adj() -> None:
    """Runs in the child between fork and exec: make it (and its children) the OOM killer's first victim."""
    with open("/proc/self/oom_score_adj", "w") as fh:
        fh.write("1000")


def apply_change(data_dir: Path, change: dict[str, Any]) -> None:
    """Apply one write-list entry (README 6.4) by byte replacement, temporary file and rename."""
    shard = data_dir / change["shard"]
    lines = shard.read_bytes().split(b"\n")
    key = f'{{"id":"{change["id"]}",'.encode()
    old = f'"updated":"{change["old"]}"'.encode()
    new = f'"updated":"{change["new"]}"'.encode()
    for i, line in enumerate(lines):
        if line.startswith(key):
            if line.count(old) != 1:
                raise RuntimeError(f"change {change['seq']}: old value not found in {change['shard']}")
            lines[i] = line.replace(old, new)
            break
    else:
        raise RuntimeError(f"change {change['seq']}: id {change['id']} not in {change['shard']}")
    tmp = shard.with_name(shard.name + ".tmp")
    tmp.write_bytes(b"\n".join(lines))
    os.rename(tmp, shard)


def hardlink_copy(src: Path, dst: Path) -> None:
    """Run copy (README 9.5): nodes/ and edges/ with hard links to every shard of the dataset."""
    for sub in ("nodes", "edges"):
        (dst / sub).mkdir(parents=True)
        for f in (src / sub).iterdir():
            os.link(f, dst / sub / f.name)


@dataclass
class Outcome:
    """Result of one job process."""

    status: str
    reason: str | None = None
    records: list[dict[str, Any]] = field(default_factory=list)
    watch: dict[str, Any] = field(default_factory=dict)
    log: list[str] = field(default_factory=list)


class PrepError(Exception):
    """The job could not be prepared (recorded as failed, no process started)."""


class Launcher:
    """Runs one batch."""

    def __init__(self, batch: dict[str, Any], args: argparse.Namespace) -> None:
        self.batch = batch
        self.args = args
        self.host = os.environ["GRAPHMGR_SPIKE_HOST"]
        self.data = Path(os.environ["GRAPHMGR_SPIKE_DATA"])
        self.dataset_root = Path(args.dataset_root) if args.dataset_root else self.data
        self.lang = batch["lang"]
        self.host_run = batch["host_run"]
        if HOST_OF_RUN.get(self.host_run) != self.host:
            raise SystemExit(f"launcher: host_run {self.host_run} does not run on host {self.host}")
        if not LABEL.match(batch.get("label", "")):
            raise SystemExit("launcher: batch label must match [a-z0-9]+(-[a-z0-9]+)*")
        self.parallelism = 8 if self.host_run == "nxt-w8" else os.cpu_count() or 1
        self.cap = args.cap_seconds
        # README 9.7: the limit is computed per job at job start; --limit-bytes (test only) fixes it.
        self.fixed_limit: int | None = args.limit_bytes
        self.name = batch_stamp() + "-" + batch["label"]
        results = Path(args.results_dir) if args.results_dir else PERF / "results"
        self.out_dir = results / self.lang / self.host_run
        self.result_file = self.out_dir / f"{self.name}.jsonl"
        self.log_dir = self.out_dir / "logs" / self.name
        self.commit = subprocess.run(
            ["git", "-C", str(PERF), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
        versions = json.loads((PERF / "versions.json").read_text())
        self.override = versions.get("overrides", {}).get(self.host, [])
        self.checker = RecordChecker()
        self.counts: dict[str, int] = {}

    # -- commands -----------------------------------------------------------------------------------------------

    def command(self, variant: str, job_path: Path) -> tuple[list[str], dict[str, str]]:
        """Command and extra environment for a job (README 9.3 table)."""
        extra: dict[str, str] = {}
        if self.args.test_command:
            cmd = [
                f"{os.environ['GRAPHMGR_SPIKE_VENV']}/bin/python",
                str(Path(self.args.test_command).resolve()),
                "run",
            ]
        elif self.lang == "csharp":
            cmd = [str(PERF / "dotnet/bin/Release/net10.0/spike-bench"), "run"]
            if self.host_run == "nxt-w8":
                extra |= {"DOTNET_PROCESSOR_COUNT": "8", "DOTNET_GCNoAffinitize": "1"}
            if variant == "par-sgc":
                extra["DOTNET_gcServer"] = "1"
        elif self.lang == "python":
            venv = os.environ["GRAPHMGR_SPIKE_VENV_FT" if variant.startswith("cpython-ft-") else "GRAPHMGR_SPIKE_VENV"]
            cmd = [f"{venv}/bin/python", str(PERF / "python/bench.py"), "run"]
        elif variant == "git":
            cmd = [f"{os.environ['GRAPHMGR_SPIKE_VENV']}/bin/python", str(PERF / "scripts/git_bench.py"), "run"]
        elif variant.startswith("trivial"):
            cmd = [f"{os.environ['GRAPHMGR_SPIKE_VENV']}/bin/python", str(PERF / "scripts/trivial_bench.py"), "run"]
        else:
            raise SystemExit(f"launcher: no command for {self.lang}/{variant}")
        return [*cmd, str(job_path)], extra

    def build(self) -> None:
        """C#: build the benchmark once per batch (locked restore), before any job."""
        if self.lang != "csharp":
            return
        proj = str(PERF / "dotnet/Bench.csproj")
        subprocess.run(["dotnet", "restore", "--locked-mode", proj], check=True)
        subprocess.run(
            ["dotnet", "build", "-c", "Release", "--no-restore", "-nologo", "-p:UseSharedCompilation=false", proj],
            check=True,
        )

    # -- records ------------------------------------------------------------------------------------------------

    def base_record(self, cfg: dict[str, Any], cell: dict[str, Any], status: str, reason: str) -> dict[str, Any]:
        """A launcher-written record (metric run) for a cell."""
        series = cell["series"]
        return {
            "lang": self.lang,
            "variant": cfg["variant"],
            "lib": cfg["lib"],
            "host": self.host,
            "host_run": self.host_run,
            "measurement": cfg["measurement"],
            "metric": "run",
            "size": cell["size"],
            "ratio": cfg["ratio"],
            "shard_chars": cfg["shard_chars"],
            "value": None,
            "unit": None,
            "run": cell["run"],
            "status": status,
            "reason": reason,
            "timestamp": utc_now(),
            "params": {
                "job_id": cell.get("job_id"),
                "cache": series.get("cache"),
                "changes": series.get("changes"),
                "fsync": None,
                "kind": None,
                "query": None,
                "threads": None,
                "workers": None,
                "gc": None,
                "parser": None,
                "runtime": None,
                "seed": SEED,
                "sqlite_version": None,
                "limit_bytes": None,
                "peak_pss_bytes": None,
                "peak_rss_bytes": None,
                "peak_hwm_bytes": None,
                "machine_load": cell.get("machine_load"),
                "cached_share": cell.get("cached_share"),
                "bench_commit": self.commit,
                "override": self.override,
            },
        }

    def fill(self, rec: dict[str, Any], cell: dict[str, Any], watch: dict[str, Any]) -> dict[str, Any]:
        """Fill the launcher fields into a record and restore the key order of section 12.1."""
        params = dict(rec.get("params") or {})
        params.update(
            {
                "limit_bytes": watch.get("limit_bytes"),
                "peak_pss_bytes": watch.get("peak_pss_bytes"),
                "peak_rss_bytes": watch.get("peak_rss_bytes"),
                "peak_hwm_bytes": watch.get("peak_hwm_bytes"),
                "machine_load": cell.get("machine_load"),
                "cached_share": cell.get("cached_share"),
                "bench_commit": self.commit,
                "override": self.override,
            }
        )
        out = {k: rec.get(k) for k in KEYS}
        out["params"] = {k: params.get(k) for k in PARAM_KEYS}
        extra = (set(rec) - set(KEYS)) | (set(params) - set(PARAM_KEYS))
        if extra:
            out["params"]["__unknown__"] = sorted(extra)  # makes the schema check fail with the names
        return out

    def identity_errors(self, rec: dict[str, Any], cfg: dict[str, Any], cell: dict[str, Any]) -> list[str]:
        """Fields a benchmark record must copy from its job.

        README 10: M2 is measured in the M1 ``warm`` job, so an M1 job with cache ``warm`` may also write records with
        ``measurement`` = ``M2``.
        """
        meas = cfg["measurement"]
        if rec.get("measurement") == "M2" and meas == "M1" and cell["series"].get("cache") == "warm":
            meas = "M2"
        want = {
            "lang": self.lang,
            "variant": cfg["variant"],
            "lib": cfg["lib"],
            "host": self.host,
            "host_run": self.host_run,
            "measurement": meas,
            "size": cell["size"],
            "ratio": cfg["ratio"],
            "shard_chars": cfg["shard_chars"],
            "run": cell["run"],
        }
        errs = [f"{k} {rec.get(k)!r} != job {v!r}" for k, v in want.items() if rec.get(k) != v]
        params = rec.get("params") or {}
        if params.get("job_id") != cell["job_id"]:
            errs.append(f"job_id {params.get('job_id')!r} != job {cell['job_id']}")
        for k in SERIES_KEYS:
            if k == "changes" and cfg["measurement"] == "M7":
                continue  # M7: changes is an in-process series (README 10)
            if params.get(k) != cell["series"].get(k):
                errs.append(f"params.{k} {params.get(k)!r} != job {cell['series'].get(k)!r}")
        return errs

    def write(self, rec: dict[str, Any]) -> None:
        """Append one record to the batch result file."""
        errs = self.checker.errors(rec)
        if errs:
            raise RuntimeError(f"launcher produced an invalid record: {errs}")
        with open(self.result_file, "a") as fh:
            fh.write(json.dumps(rec, separators=(",", ":")) + "\n")
        self.counts[rec["status"]] = self.counts.get(rec["status"], 0) + 1

    # -- one job ------------------------------------------------------------------------------------------------

    def prepare(self, cfg: dict[str, Any], cell: dict[str, Any], work: Path) -> dict[str, Any]:
        """Work directory, run copies, cache copy, eviction or pre-read, cached share, job file.

        The machine load is read before, in ``run_cell`` (README 9.3 step 1).
        """
        dataset = f"{cell['size']}-r{cfg['ratio']}-c{cfg['shard_chars']}"
        dataset_dir = self.dataset_root / dataset
        if not (dataset_dir / "manifest.json").is_file():
            raise PrepError(f"dataset {dataset_dir} missing")
        work.mkdir(parents=True)
        meas = cfg["measurement"]
        data_dir = dataset_dir
        if meas in WRITING:
            data_dir = work / "data"
            hardlink_copy(dataset_dir, data_dir)
        if meas == "M3":
            # README 6.4, 10: the fsync series starts from a fresh run copy (both lists apply to original bytes).
            hardlink_copy(dataset_dir, work / "data-fsync")
        cache_db = None
        if meas in CACHE_JOBS:
            changes = cell["series"].get("changes")
            for line in (dataset_dir / "writes" / f"m6c-{changes}.jsonl").read_text().splitlines():
                apply_change(data_dir, json.loads(line))
            prepared = self.data / "sqlite-cache" / self.lang / dataset / "cache.db"
            if not prepared.is_file():
                self.prep_cache(cfg, cell, dataset_dir, prepared)
            cache_db = work / "cache.db"
            shutil.copyfile(prepared, cache_db)
        files = data_files(data_dir) + ([cache_db] if cache_db else [])  # data-fsync holds the same files
        cache = cell["series"].get("cache")
        # M4 part (s) and M7 run warm by their definition (README 9.2, 10): the data files are pre-read.
        warm_by_definition = cache is None and (
            meas == "M7" or (meas == "M4" and cfg["variant"] in ("st", "cpython-st"))
        )
        if cache == "cold":
            evict(files)
        elif cache == "warm" or warm_by_definition:
            preread(files)
        cell["cached_share"] = round(cached_share(files), 6) if cache or warm_by_definition else None
        job = {
            "job_id": cell["job_id"],
            "lang": self.lang,
            "variant": cfg["variant"],
            "lib": cfg["lib"],
            "measurement": meas,
            "host": self.host,
            "host_run": self.host_run,
            "size": cell["size"],
            "ratio": cfg["ratio"],
            "shard_chars": cfg["shard_chars"],
            "run": cell["run"],
            "series": {k: cell["series"].get(k) for k in SERIES_KEYS},
            "parallelism": self.parallelism,
            "seed": SEED,
            "dataset_dir": str(dataset_dir),
            "data_dir": str(data_dir),
            "work_dir": str(work),
            "cache_db": str(cache_db) if cache_db else None,
            "records_path": str(work / "records.jsonl"),
            "spike_perf_dir": str(PERF),
        }
        (work / "job.json").write_text(json.dumps(job, indent=1) + "\n")
        return job

    def prep_cache(self, cfg: dict[str, Any], cell: dict[str, Any], dataset_dir: Path, target: Path) -> None:
        """README 9.6: build the prepared SQLite cache with a preparation job (no records).

        Success: exit code 0, ``cache_db`` exists and no non-empty ``-wal`` file is left next to it (the job must
        checkpoint before it exits, because only ``cache.db`` is copied into the jobs).
        """
        job_id = str(uuid.uuid4())
        work = self.data / "tmp" / f"run-{job_id}"
        work.mkdir(parents=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        job = {
            "job_id": job_id,
            "lang": self.lang,
            "variant": cfg["variant"],
            "lib": cfg["lib"],
            "measurement": "prep-cache",
            "host": self.host,
            "host_run": self.host_run,
            "size": cell["size"],
            "ratio": cfg["ratio"],
            "shard_chars": cfg["shard_chars"],
            "run": 0,
            "series": {k: None for k in SERIES_KEYS},
            "parallelism": self.parallelism,
            "seed": SEED,
            "dataset_dir": str(dataset_dir),
            "data_dir": str(dataset_dir),
            "work_dir": str(work),
            "cache_db": str(target),
            "records_path": str(work / "records.jsonl"),
            "spike_perf_dir": str(PERF),
        }
        (work / "job.json").write_text(json.dumps(job, indent=1) + "\n")
        out = self.execute(cfg, job, work, prep=True)
        shutil.rmtree(work, ignore_errors=True)
        wal = target.with_name(target.name + "-wal")
        reason = out.reason if out.status != "ok" else None
        if reason is None and not target.is_file():
            reason = "no cache file"
        if reason is None and wal.is_file() and wal.stat().st_size > 0:
            reason = f"{wal.name} not empty ({wal.stat().st_size} bytes): no checkpoint before exit"
        if reason is not None:
            for f in (target, wal, target.with_name(target.name + "-shm")):
                f.unlink(missing_ok=True)
            raise PrepError(f"prep-cache failed: {reason}")

    def execute(self, cfg: dict[str, Any], job: dict[str, Any], work: Path, prep: bool = False) -> Outcome:
        """Start the benchmark process and supervise it until exit (steps 2 to 5 of README 9.3).

        ``prep``: a preparation job (README 9.6): success is exit code 0; no ready signal or records expected.
        """
        job_path = work / "job.json"
        cmd, extra = self.command(cfg["variant"], job_path)
        env = os.environ | extra
        r_fd, w_fd = os.pipe()
        env["GRAPHMGR_SPIKE_READY_FD"] = str(w_fd)
        out = Outcome("ok")
        # README 9.7, REQ-008: available memory at job start minus 5 % of RAM (after preparation, before T0).
        limit = self.fixed_limit if self.fixed_limit is not None else default_limit()
        with open(work / "stdout.txt", "wb") as stdout, open(work / "stderr.txt", "wb") as stderr:
            t0 = mono_ns()
            env["GRAPHMGR_SPIKE_T0_NS"] = str(t0)
            # preexec_fn is safe here: the launcher has no threads while it starts a job (MemWatch.close()).
            proc = subprocess.Popen(
                cmd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=stdout,
                stderr=stderr,
                pass_fds=(w_fd,),
                start_new_session=True,
                preexec_fn=set_oom_score_adj,  # noqa: PLW1509
            )
        os.close(w_fd)
        out.log.append(f"command: {' '.join(cmd)}")
        out.log.append(f"extra env: {extra}")
        out.log.append(
            f"t0_ns: {t0}; limit_bytes: {limit} ({'fixed' if self.fixed_limit is not None else 'job start'})"
        )
        watch = MemWatch(os.getpid(), limit, include_root=False, simulate_low_after=self.args.simulate_low_after)
        ready_ns = ready_recv = None
        buf = b""
        pipe_open = True
        next_poll = mono_ns()
        cap_at = t0 + self.cap * 1_000_000_000
        poll_ns = int(POLL_S * 1e9)
        status_word = None
        while True:
            pid, wstatus = os.waitpid(proc.pid, os.WNOHANG)
            if pid:
                status_word = wstatus
                break
            now = mono_ns()
            if now >= cap_at:
                watch.kill_tree()
                out.status, out.reason = "stopped", f"time cap {self.cap} s"
                break
            if now >= next_poll:
                if watch.poll():
                    watch.kill_tree()
                    out.status, out.reason = "stopped", watch.reason
                    break
                next_poll += poll_ns
            timeout = max(0.0, (min(next_poll, cap_at) - mono_ns()) / 1e9)
            if pipe_open:
                readable, _, _ = select.select([r_fd], [], [], timeout)
                if readable:
                    data = os.read(r_fd, 4096)
                    if not data:
                        pipe_open = False
                    buf += data
                    if ready_ns is None and b"\n" in buf:
                        ready_recv = mono_ns()
                        ready_ns = self.parse_ready(buf, out)
            else:
                time.sleep(min(timeout, 0.01))
        if status_word is None:
            _, status_word = os.waitpid(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status_word)
        end_ns = mono_ns()
        # Children that outlived the benchmark process are killed; orphans reparented to us are reaped.
        leftovers = watch.kill_tree()
        if leftovers:
            out.log.append(f"killed {leftovers} leftover processes")
        while True:
            try:
                if os.waitpid(-1, os.WNOHANG)[0] == 0:
                    break
            except ChildProcessError:
                break
        watch.close()
        if pipe_open:
            os.set_blocking(r_fd, False)
            try:
                while data := os.read(r_fd, 4096):
                    buf += data
            except BlockingIOError:
                pass
            if ready_ns is None and b"\n" in buf:
                ready_recv = mono_ns()
                ready_ns = self.parse_ready(buf, out)
        os.close(r_fd)
        # wait4's ru_maxrss is not used: after fork and exec it includes the RSS of the forked launcher image.
        out.watch = watch.summary()
        rc = proc.returncode
        out.log.append(f"exit: {rc} ({'signal ' + sig_name(-rc) if rc < 0 else 'code'})")
        out.log.append(f"ready_ns: {ready_ns}; received_ns: {ready_recv}; end_ns: {end_ns}")
        if ready_ns is not None:
            out.log.append(f"t1_ms (ready - t0): {(ready_ns - t0) / 1e6:.3f}; receive delay ms: "
                           f"{(ready_recv - ready_ns) / 1e6:.3f}")  # fmt: skip
        out.log.append(f"wall ms (t0 to exit seen): {(end_ns - t0) / 1e6:.3f}")
        out.log.append(f"watchdog: {json.dumps(out.watch)}")
        stderr_tail = deque((work / "stderr.txt").read_text(errors="replace").splitlines(), maxlen=50)
        last = stderr_tail[-1] if stderr_tail else ""
        out.log.append("stderr (last 50 lines):")
        out.log.extend(f"  {line}" for line in stderr_tail)
        if out.status == "stopped":
            return out
        if prep:
            if rc != 0:
                out.status, out.reason = "failed", f"exit code {rc}: {last}"
            return out
        if rc not in (0, 3):
            what = f"signal {sig_name(-rc)}" if rc < 0 else f"exit code {rc}"
            out.status, out.reason = "failed", f"{what}: {last}" if last else what
            return out
        if rc == 0 and ready_ns is None:
            out.status, out.reason = "failed", "no ready signal"
            return out
        records_path = work / "records.jsonl"
        lines = records_path.read_text().splitlines() if records_path.exists() else []
        try:
            out.records = [json.loads(line) for line in lines]
        except json.JSONDecodeError as e:
            out.status, out.reason = "failed", f"invalid records: {e}"
            return out
        if ready_ns is not None:
            for rec in out.records:
                if rec.get("metric") == "t1" and isinstance(rec.get("value"), (int, float)):
                    delta = abs(rec["value"] - (ready_ns - t0) / 1e6)
                    out.log.append(f"t1 record {rec['value']} ms, ready line gives {(ready_ns - t0) / 1e6:.3f} ms")
                    if delta > 0.002:
                        out.status, out.reason = "failed", f"t1 {rec['value']} does not match the ready signal"
                        return out
        if rc == 3:
            out.status = "failed-by-benchmark"
            if not any(r.get("status") == "failed" for r in out.records):
                out.status, out.reason = "failed", "exit code 3 without failed record"
        elif not out.records:
            out.status, out.reason = "failed", "no records"
        return out

    def parse_ready(self, buf: bytes, out: Outcome) -> int | None:
        """Parse the first line 'ready <ns>'."""
        line = buf.split(b"\n", 1)[0].decode("ascii", errors="replace")
        m = re.fullmatch(r"ready (\d+)", line)
        if not m:
            out.log.append(f"bad ready line: {line!r}")
            return None
        return int(m.group(1))

    def run_cell(self, cfg: dict[str, Any], cell: dict[str, Any]) -> Outcome:
        """One job: prepare, execute, classify; the work directory is deleted afterwards."""
        cell["job_id"] = str(uuid.uuid4())
        work = self.data / "tmp" / f"run-{cell['job_id']}"
        log = [f"cell: {json.dumps({k: v for k, v in cell.items() if k != 'job_id'})} config: {json.dumps(cfg)}"]
        log.append(f"job_id: {cell['job_id']}; batch: {self.name}; started: {utc_now()}")
        # README 9.1, 9.3 step 1: the machine load before the job, read before preparation, eviction or pre-read,
        # so that a failed preparation still gets a valid failed record.
        cell["machine_load"] = machine_load()
        cell["cached_share"] = None
        log.append(f"machine_load: {cell['machine_load']}")
        try:
            try:
                job = self.prepare(cfg, cell, work)
            except (PrepError, OSError, RuntimeError, ValueError, KeyError) as e:
                # Any preparation failure is a failed job (one failed record); the batch goes on.
                out = Outcome(
                    "failed", f"prepare: {e}" if isinstance(e, PrepError) else f"prepare: {type(e).__name__}: {e}"
                )
            else:
                log.append(f"cached_share: {cell['cached_share']}")
                out = self.execute(cfg, job, work)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        out.log = log + out.log + [f"outcome: {out.status}; reason: {out.reason}"]
        self.log_dir.mkdir(parents=True, exist_ok=True)
        (self.log_dir / f"{cell['job_id']}.log").write_text("\n".join(out.log) + "\n")
        return out

    def record_outcome(self, cfg: dict[str, Any], cell: dict[str, Any], out: Outcome) -> None:
        """Write the records of a measured run (run >= 1)."""
        if out.status in ("ok", "failed-by-benchmark"):
            recs = []
            for raw in out.records:
                errs = self.identity_errors(raw, cfg, cell)
                rec = self.fill(raw, cell, out.watch)
                errs += self.checker.errors(rec)
                if errs:
                    out.status, out.reason = "failed", f"invalid records: {errs[0]}"
                    break
                recs.append(rec)
            else:
                for rec in recs:
                    self.write(rec)
                return
        rec = self.base_record(cfg, cell, out.status, out.reason or out.status)
        if out.watch:
            for k in ("limit_bytes", "peak_pss_bytes", "peak_rss_bytes", "peak_hwm_bytes"):
                rec["params"][k] = out.watch.get(k)
        self.write(rec)

    # -- batch --------------------------------------------------------------------------------------------------

    def cells(self, cfg: dict[str, Any]) -> list[dict[str, Any]]:
        """All cells of a configuration in protocol order: sizes ascending, series, warm-up then runs."""
        sizes = sorted(cfg["sizes"], key=SIZES.index)
        series = [{k: s.get(k) for k in SERIES_KEYS} for s in cfg.get("series") or [{}]]
        series.sort(key=lambda s: (CACHE_ORDER[s["cache"]], s["changes"] or 0))
        result = []
        for size in sizes:
            runs = 3 if size == "s12m" or cfg["measurement"] == "M7" else 5
            first = 1 if cfg["measurement"] == "M7" else 0
            for s in series:
                for run in range(first, runs + 1):
                    result.append({"size": size, "series": s, "run": run})
        return result

    def run_config(self, cfg: dict[str, Any]) -> None:
        """Run one configuration with the stop policy (README 9.7)."""
        stop: str | None = None
        for cell in self.cells(cfg):
            tag = f"{cfg['measurement']}/{cfg['variant']}/{cfg['lib']}/r{cfg['ratio']}c{cfg['shard_chars']}"
            tag += f"/{cell['size']}/{json.dumps(cell['series'], separators=(',', ':'))}/run {cell['run']}"
            if stop is not None:
                if cell["run"] > 0:
                    self.write(self.base_record(cfg, cell, "skipped", stop))
                    print(f"skipped  {tag}", flush=True)
                continue
            out = self.run_cell(cfg, cell)
            if out.status == "stopped" and cell["run"] > 0 and self.near_limit(out):
                print(f"rerun    {tag}: {out.reason} (pss peak within 5 % of the limit)", flush=True)
                out = self.run_cell(cfg, cell)
            if cell["run"] > 0:
                self.record_outcome(cfg, cell, out)  # may turn the outcome into failed (invalid records)
            shown = "failed" if out.status == "failed-by-benchmark" else out.status
            print(f"{shown:8} {tag}{': ' + out.reason if out.reason else ''}", flush=True)
            if cell["run"] == 0:
                continue  # warm-up: never written, triggers nothing
            if out.status == "stopped":
                stop = (
                    f"stop policy: {self.host_run}/{cfg['measurement']}/{cell['size']}/run {cell['run']}: {out.reason}"
                )
        if cfg["measurement"] == "M7":
            # README 10: one repository copy at a time; the s12m copy outlives its jobs until the last run, and a
            # stopped or failed job may leave one behind.
            shutil.rmtree(self.data / "m7", ignore_errors=True)

    def near_limit(self, out: Outcome) -> bool:
        """A memory-limit stop whose PSS peak is within 5 % of the job's limit is rerun once (REQ-008).

        Only stops for the run's limit qualify; a stop for low system memory is not rerun.
        """
        if not (out.reason or "").startswith("memory limit"):
            return False
        limit = out.watch["limit_bytes"]
        return abs(out.watch["peak_pss_bytes"] - limit) <= 0.05 * limit

    def run(self) -> int:
        """Run the whole batch."""
        self.build()
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), "prctl(PR_SET_CHILD_SUBREAPER)")
        self.out_dir.mkdir(parents=True, exist_ok=True)
        limit = f"{self.fixed_limit} bytes (fixed)" if self.fixed_limit is not None else "per job"
        print(f"batch {self.name}: host {self.host}, host_run {self.host_run}, limit {limit}, "
              f"cap {self.cap} s, commit {self.commit}, results {self.result_file}", flush=True)  # fmt: skip
        for cfg in self.batch["configurations"]:
            cfg = {"lib": "none", **cfg}
            self.run_config(cfg)
        self.result_file.touch()
        print(f"batch {self.name} done: {self.counts}; results {self.result_file}", flush=True)
        return 0


def main() -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--dataset-root", help="directory holding the datasets (default $GRAPHMGR_SPIKE_DATA)")
    parser.add_argument("--results-dir", help="default spike/perf/results")
    parser.add_argument("--cap-seconds", type=int, default=CAP_SECONDS, help="test only; default 1800")
    parser.add_argument("--limit-bytes", type=int, default=None, help="test only; default per job available - 5 %% RAM")
    parser.add_argument("--simulate-low-after", type=float, default=None, help="test only: system check after S s")
    parser.add_argument("--test-command", help="test only: script run instead of every benchmark (test_bench.py)")
    args = parser.parse_args()
    for var in ("GRAPHMGR_SPIKE_HOST", "GRAPHMGR_SPIKE_DATA", "GRAPHMGR_SPIKE_VENV", "GRAPHMGR_SPIKE_VENV_FT"):
        if var not in os.environ:
            print(f"launcher: {var} not set; source spike/perf/scripts/spike_env.sh first", file=sys.stderr)
            return 2
    batch = json.loads(args.batch.read_text())
    return Launcher(batch, args).run()


if __name__ == "__main__":
    sys.exit(main())
