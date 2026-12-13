"""Memory watchdog for the GraphMgr perf spike (FEAT feat-3-spike-base, REQ-008, README section 9.7).

No cgroups, no ``ulimit``: every poll (the launcher polls every 100 ms) checks the proportional set size (PSS, from
``/proc/<pid>/smaps_rollup``) sum of the whole benchmark process tree and stops the tree (``SIGKILL``) when it
exceeds the run's limit (available memory at job start minus 5 % of total RAM; the launcher computes it per job
with ``default_limit``), or when the system's available memory falls below 5 % of total RAM. It records the limit,
the tree's PSS peak, the sampled tree RSS peak and the sum of the kernel-tracked per-process peaks (``VmHWM``, the
last value seen per process).

Cost control (implementation decision, Phase 130): reading ``smaps_rollup`` walks the page tables, about 16 ms of
kernel time per GiB of resident memory (measured on nxt: 0.4 ms for an idle interpreter, 20 ms at 1 GiB, 63 ms at
4 GiB), so a literal PSS sum every 100 ms would occupy a whole core for a tree of several GiB. Every poll therefore
reads the cheap ``/proc/<pid>/status`` (``VmRSS``, ``VmHWM``, ``Threads``) of every process, and a full PSS sample
runs when (a) the PSS budget allows it (full samples use at most 10 % of one core: the next one is due ``10 x`` its
own duration after it started, so small trees get one every poll), or (b) the RSS sum exceeds the limit. Because
PSS <= RSS for every process, an RSS sum at or below the limit proves the PSS sum is below it too, so the stop
decision is the same as with a PSS sum at every poll; only the PSS peak of large trees is sampled less often
(``pss_polls`` in the summary).

The tree is found through ``/proc/<pid>/task/<tid>/children`` (no full ``/proc`` scan). The launcher makes itself
a child subreaper and watches its own descendants (``include_root=False``), so orphaned grandchildren stay in
the tree. The module is named ``memwatch`` because the Python environment also contains the ``watchdog`` package.

Library use: ``MemWatch``, ``default_limit``, ``meminfo``. CLI, runs a command under the watchdog:

    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/memwatch.py [--limit-bytes N] [--simulate-low-after S]
        -- COMMAND...

prints one JSON line with the outcome. Standard library only.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

POLL_S = 0.1
SYSTEM_FLOOR = 0.05
PSS_DUTY = 0.10
# Levels of PARALLEL_FROM or more processes are visited in POOL_THREADS interleaved chunks by threads (the /proc
# reads release the GIL), so that one poll over 120 processes stays below 10 ms (ACC-005).
PARALLEL_FROM = 16
POOL_THREADS = 4

# (pss or None, rss, hwm) of a process
Sample = tuple[int | None, int, int | None]


def meminfo() -> dict[str, int]:
    """/proc/meminfo in bytes (only the fields with a kB unit)."""
    result: dict[str, int] = {}
    with open("/proc/meminfo") as fh:
        for line in fh:
            key, rest = line.split(":", 1)
            parts = rest.split()
            if len(parts) == 2 and parts[1] == "kB":
                result[key] = int(parts[0]) * 1024
    return result


def default_limit() -> int:
    """The run limit (REQ-008): available memory now minus 5 % of total RAM."""
    m = meminfo()
    return m["MemAvailable"] - int(m["MemTotal"] * SYSTEM_FLOOR)


def _read(path: str) -> bytes:
    fd = os.open(path, os.O_RDONLY)
    try:
        return os.read(fd, 8192)
    finally:
        os.close(fd)


def _field(buf: bytes, key: bytes) -> int | None:
    """Integer after ``key`` up to the end of its line (a trailing ``kB`` means KiB)."""
    i = buf.find(key)
    if i < 0:
        return None
    i += len(key)
    end = buf.find(b"\n", i)
    parts = buf[i : end if end >= 0 else None].split()
    return int(parts[0]) * (1024 if len(parts) > 1 and parts[1] == b"kB" else 1)


def visit(pid: int, mode: str = "full") -> tuple[Sample | None, list[int]]:
    """One process: (sample or None if gone, zombie or mode 'tree'; direct children over all threads).

    mode ``full``: status and smaps_rollup; ``cheap``: status only (pss None); ``tree``: children only.
    """
    smp: Sample | None = None
    threads = None
    if mode != "tree":
        try:
            status = _read(f"/proc/{pid}/status")
            threads = _field(status, b"\nThreads:")
            rss = _field(status, b"\nVmRSS:")
            if rss is not None:  # kernel threads and zombies have no VmRSS
                pss = None
                if mode == "full":
                    rollup = _read(f"/proc/{pid}/smaps_rollup")
                    pss = _field(rollup, b"\nPss:")
                    rss = _field(rollup, b"\nRss:") or rss
                    if pss is None:
                        rss = None
                if rss is not None:
                    smp = (pss, rss, _field(status, b"\nVmHWM:"))
        except (OSError, ValueError):
            pass
    kids: list[int] = []
    tids = [str(pid)]
    if threads is None or threads > 1:
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            return smp, kids
    for tid in tids:
        try:
            kids.extend(int(c) for c in _read(f"/proc/{pid}/task/{tid}/children").split())
        except OSError:
            pass
    return smp, kids


def _visit_chunk(job: tuple[list[int], str]) -> list[tuple[Sample | None, list[int]]]:
    pids, mode = job
    return [visit(pid, mode) for pid in pids]


class MemWatch:
    """Watches the process tree below ``root_pid`` (including it unless ``include_root`` is false)."""

    def __init__(
        self,
        root_pid: int,
        limit_bytes: int,
        *,
        include_root: bool = True,
        simulate_low_after: float | None = None,
    ) -> None:
        self.root_pid = root_pid
        self.include_root = include_root
        self.limit_bytes = limit_bytes
        self.system_floor_bytes = int(meminfo()["MemTotal"] * SYSTEM_FLOOR)
        self.simulate_low_at = None if simulate_low_after is None else time.monotonic() + simulate_low_after
        self.peak_pss = 0
        self.peak_rss = 0
        self.hwm: dict[int, int] = {}
        self.polls = 0
        self.pss_polls = 0
        self.max_procs = 0
        self.last_pss_ms = 0.0
        self.next_full = 0.0
        self.reason: str | None = None
        self._pool: ThreadPoolExecutor | None = None

    def _walk(self, mode: str) -> list[tuple[int, Sample | None]]:
        """Visit the tree level by level; levels of PARALLEL_FROM or more processes in parallel chunks."""
        result: list[tuple[int, Sample | None]] = []
        smp, level = visit(self.root_pid, mode if self.include_root else "tree")
        if self.include_root:
            result.append((self.root_pid, smp))
        while level:
            if mode != "tree" and len(level) >= PARALLEL_FROM:
                if self._pool is None:
                    self._pool = ThreadPoolExecutor(POOL_THREADS, thread_name_prefix="memwatch")
                jobs = [(level[i::POOL_THREADS], mode) for i in range(POOL_THREADS)]
                parts = list(self._pool.map(_visit_chunk, jobs))
                visited = [parts[i % POOL_THREADS][i // POOL_THREADS] for i in range(len(level))]
            else:
                visited = [visit(pid, mode) for pid in level]
            nxt: list[int] = []
            for pid, (smp, kids) in zip(level, visited, strict=True):
                result.append((pid, smp))
                nxt.extend(kids)
            level = nxt
        return result

    def tree(self) -> list[int]:
        """All pids of the tree (breadth-first)."""
        return [pid for pid, _ in self._walk("tree")]

    @property
    def peak_hwm(self) -> int:
        """Sum of the last VmHWM seen per process."""
        return sum(self.hwm.values())

    def _sums(self, visited: list[tuple[int, Sample | None]]) -> tuple[int, int]:
        pss_sum = rss_sum = 0
        for pid, smp in visited:
            if smp is None:
                continue
            pss_sum += smp[0] or 0
            rss_sum += smp[1]
            if smp[2] is not None and smp[2] >= self.hwm.get(pid, 0):
                self.hwm[pid] = smp[2]
        return pss_sum, rss_sum

    def poll(self) -> str | None:
        """One sample: update the peaks; return the stop reason if the tree must be stopped (once)."""
        start = time.monotonic()
        full = start >= self.next_full
        visited = self._walk("full" if full else "cheap")
        pss_sum, rss_sum = self._sums(visited)
        if not full and rss_sum > self.limit_bytes:
            full = True  # PSS may exceed the limit only if RSS does: measure it now
            start = time.monotonic()
            visited = self._walk("full")
            pss_sum, rss_sum = self._sums(visited)
        if full:
            took = time.monotonic() - start
            self.last_pss_ms = took * 1000
            self.next_full = start + took / PSS_DUTY
            self.pss_polls += 1
            self.peak_pss = max(self.peak_pss, pss_sum)
        self.polls += 1
        self.max_procs = max(self.max_procs, len(visited))
        self.peak_rss = max(self.peak_rss, rss_sum)
        if self.reason is not None:
            return None
        if full and pss_sum > self.limit_bytes:
            self.reason = f"memory limit: pss {pss_sum} > {self.limit_bytes}"
        elif self.simulate_low_at is not None and time.monotonic() >= self.simulate_low_at:
            self.reason = "system memory below 5 % (simulated)"
        elif meminfo()["MemAvailable"] < self.system_floor_bytes:
            self.reason = "system memory below 5 %"
        return self.reason

    def kill_tree(self) -> int:
        """SIGKILL every process of the tree until none is left alive; returns the number of signals sent."""
        sent = 0
        for _ in range(100):
            alive = [p for p, smp in self._walk("cheap") if p != os.getpid() and smp is not None]
            if not alive:
                break
            for pid in alive:
                try:
                    os.kill(pid, signal.SIGKILL)
                    sent += 1
                except ProcessLookupError:
                    pass
            time.sleep(0.01)
        return sent

    def close(self) -> None:
        """Stop the sampling threads (the launcher has no threads while it starts a job)."""
        if self._pool is not None:
            self._pool.shutdown()
            self._pool = None

    def summary(self) -> dict[str, object]:
        """The values the launcher writes into ``params`` and the log."""
        return {
            "limit_bytes": self.limit_bytes,
            "peak_pss_bytes": self.peak_pss,
            "peak_rss_bytes": self.peak_rss,
            "peak_hwm_bytes": self.peak_hwm,
            "reason": self.reason,
            "polls": self.polls,
            "pss_polls": self.pss_polls,
            "last_pss_ms": round(self.last_pss_ms, 3),
            "max_procs": self.max_procs,
        }


def main() -> int:
    """Run a command under the watchdog (standalone use and tests)."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit-bytes", type=int, default=None, help="default: available minus 5 %% of RAM")
    parser.add_argument("--simulate-low-after", type=float, default=None, help="test: system check fires after S s")
    parser.add_argument("command", nargs="+")
    args = parser.parse_args()
    limit = args.limit_bytes if args.limit_bytes is not None else default_limit()
    proc = subprocess.Popen(args.command, start_new_session=True)
    watch = MemWatch(proc.pid, limit, simulate_low_after=args.simulate_low_after)
    status = "ok"
    while proc.poll() is None:
        if watch.poll():
            watch.kill_tree()
            status = "stopped"
        time.sleep(POLL_S)
    watch.close()
    print(json.dumps({"status": status, "returncode": proc.returncode, **watch.summary()}))
    return 0 if status == "ok" and proc.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
