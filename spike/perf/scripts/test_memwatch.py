"""Watchdog tests for ACC-005 (FEAT feat-3-spike-base, REQ-008). Run on every host:

    source spike/perf/scripts/spike_env.sh
    "$GRAPHMGR_SPIKE_VENV/bin/python" spike/perf/scripts/test_memwatch.py

Tests (allocations are kept small; explicit low limits, nothing exhausts host memory):

1. ``alloc``: a process that allocates without bound (16 MiB every 20 ms) is stopped at a 256 MiB limit.
2. ``shared``: a parent touches 256 MiB and forks 4 children that keep the pages shared; the tree's PSS sum stays
   near 256 MiB (no double counting) while the RSS sum is about 5 x 256 MiB; a 512 MiB limit does not fire.
3. ``poll120``: one poll over a tree of 120 processes takes less than 10 ms (100 polls at the real 100 ms interval;
   passes if the p95 is below 10 ms; min, median, p95 and max are reported).
4. ``system``: a simulated low system memory (test parameter) triggers the system check and stops the tree.
5. ``large`` (cost control): for a 1 GiB process the full PSS samples are spaced by their cost (fewer PSS polls
   than polls); with the limit lowered below its RSS, the next poll forces a PSS sample and stops it.

Prints one JSON line per test and exits 0 if all pass. Standard library only.
"""

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from memwatch import POLL_S, MemWatch

MIB = 1 << 20

ALLOC = """
import time
keep = []
while True:
    keep.append(b"\\x01" * (16 << 20))
    time.sleep(0.02)
"""

SHARED = """
import os, signal, sys
data = b"\\x01" * (256 << 20)
kids = []
for _ in range(4):
    pid = os.fork()
    if pid == 0:
        signal.pause()
        os._exit(0)
    kids.append(pid)
print("ready", flush=True)
signal.pause()
"""

FANOUT = """
import os, signal, sys
n = int(sys.argv[1])
for _ in range(n - 1):
    if os.fork() == 0:
        signal.pause()
        os._exit(0)
print("ready", flush=True)
signal.pause()
"""

SLEEPER = "import time\ntime.sleep(600)\n"


def spawn(code: str, *args: str) -> subprocess.Popen[str]:
    """Start a test process in its own session, stdout piped."""
    return subprocess.Popen(
        [sys.executable, "-I", "-c", code, *args], stdout=subprocess.PIPE, text=True, start_new_session=True
    )


def watch_until_stop(proc: subprocess.Popen[str], watch: MemWatch, timeout: float) -> tuple[str, float]:
    """Poll every 100 ms until the watchdog fires or the timeout; returns status and seconds."""
    t = time.monotonic()
    while time.monotonic() - t < timeout:
        if watch.poll():
            watch.kill_tree()
            proc.wait(5)
            return "stopped", time.monotonic() - t
        time.sleep(POLL_S)
    watch.kill_tree()
    proc.wait(5)
    return "not stopped", time.monotonic() - t


def test_alloc() -> dict[str, object]:
    """Unbounded allocation stopped at the limit."""
    limit = 256 * MIB
    proc = spawn(ALLOC)
    watch = MemWatch(proc.pid, limit)
    status, secs = watch_until_stop(proc, watch, 30)
    ok = status == "stopped" and watch.peak_pss > limit and proc.returncode == -9
    ok = ok and (watch.reason or "").startswith("memory limit: pss ")
    return {"seconds": round(secs, 2), "status": status, "returncode": proc.returncode, **watch.summary(), "ok": ok}


def test_shared() -> dict[str, object]:
    """PSS of a forked tree with shared pages is not double counted."""
    limit = 512 * MIB
    proc = spawn(SHARED)
    assert proc.stdout is not None
    proc.stdout.readline()
    watch = MemWatch(proc.pid, limit)
    for _ in range(10):
        watch.poll()
        time.sleep(POLL_S)
    fired = watch.reason
    procs = len(watch.tree())
    watch.kill_tree()
    proc.wait(5)
    shared = 256 * MIB
    ok = fired is None and procs == 5 and watch.peak_pss < shared + 64 * MIB and watch.peak_rss > 4.5 * shared
    return {
        "procs": procs,
        "peak_pss_mib": round(watch.peak_pss / MIB, 1),
        "peak_rss_mib": round(watch.peak_rss / MIB, 1),
        "peak_hwm_mib": round(watch.peak_hwm / MIB, 1),
        "rss_over_pss": round(watch.peak_rss / watch.peak_pss, 2),
        "limit_mib": limit // MIB,
        "fired": fired,
        "ok": ok,
    }


def test_poll120() -> dict[str, object]:
    """One poll over 120 processes takes less than 10 ms."""
    proc = spawn(FANOUT, "120")
    assert proc.stdout is not None
    proc.stdout.readline()
    watch = MemWatch(proc.pid, 1 << 40)
    procs = len(watch.tree())
    times = []
    for _ in range(100):
        before = watch.pss_polls
        t = time.perf_counter_ns()
        watch.poll()
        if watch.pss_polls > before:  # only full PSS polls count
            times.append((time.perf_counter_ns() - t) / 1e6)
        time.sleep(POLL_S)
    watch.kill_tree()
    watch.close()
    proc.wait(5)
    times.sort()
    p95 = times[int(0.95 * len(times)) - 1]
    return {
        "procs": procs,
        "polls": watch.polls,
        "pss_polls": len(times),
        "min_ms": round(times[0], 3),
        "median_ms": round(statistics.median(times), 3),
        "p95_ms": round(p95, 3),
        "max_ms": round(times[-1], 3),
        "ok": procs == 120 and p95 < 10.0,
    }


LARGE = """
import signal
data = b"\\x01" * (1 << 30)
print("ready", flush=True)
signal.pause()
"""


def test_large() -> dict[str, object]:
    """A 1 GiB process: full PSS samples are spaced by their cost; RSS above the limit forces one and stops."""
    proc = spawn(LARGE)
    assert proc.stdout is not None
    proc.stdout.readline()
    watch = MemWatch(proc.pid, 2 << 30)
    for _ in range(20):
        watch.poll()
        time.sleep(POLL_S)
    spaced = {"polls": watch.polls, "pss_polls": watch.pss_polls, "last_pss_ms": round(watch.last_pss_ms, 1)}
    watch.limit_bytes = 768 * MIB
    watch.next_full = time.monotonic() + 3600  # no budgeted full sample: only the forced one can fire
    reason = watch.poll()
    watch.kill_tree()
    proc.wait(5)
    ok = spaced["pss_polls"] < spaced["polls"] and (reason or "").startswith("memory limit: pss ")
    ok = ok and proc.returncode == -9
    return {"spaced": spaced, "forced_stop": reason, **watch.summary(), "ok": ok}


def test_system() -> dict[str, object]:
    """A simulated low system memory triggers the system check."""
    proc = spawn(SLEEPER)
    watch = MemWatch(proc.pid, 1 << 40, simulate_low_after=0.5)
    status, secs = watch_until_stop(proc, watch, 10)
    ok = status == "stopped" and (watch.reason or "").startswith("system memory below 5 %") and proc.returncode == -9
    return {"seconds": round(secs, 2), "status": status, "returncode": proc.returncode, **watch.summary(), "ok": ok}


def main() -> int:
    """Run all tests."""
    host = os.environ.get("GRAPHMGR_SPIKE_HOST", "?")
    passed = True
    for name, fn in (
        ("alloc", test_alloc),
        ("shared", test_shared),
        ("poll120", test_poll120),
        ("system", test_system),
        ("large", test_large),
    ):
        result = fn()
        passed = passed and bool(result["ok"])
        print(json.dumps({"host": host, "test": name, **result}), flush=True)
    print(f"test_memwatch on {host}: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
