"""Python benchmark of the GraphMgr perf spike (FEAT feat-2-spike-py; spike/perf/README.md, "RM").

Started by the launcher (RM 9.3), with the interpreter of the variant's environment:

    "$GRAPHMGR_SPIKE_VENV/bin/python"    spike/perf/python/bench.py run <job.json>   (GIL variants)
    "$GRAPHMGR_SPIKE_VENV_FT/bin/python" spike/perf/python/bench.py run <job.json>   (cpython-ft-*)

By hand, untimed and outside the matrix (REQ-009, ``bench_identity.py``): ``bench.py check-identity <dataset_dir>...``
checks the byte identity of every shard with the interpreter's serializer (GIL build: orjson; 3.14t: stdlib json).

Process contract (RM 9.3, ACC-012; helpers in ``bench_contract.py``): read the whole job file; assert the build and
GIL state of the variant (mismatch: ``failed`` record, exit 3); dispatch to the measurement module, which signals
ready exactly once and writes its records; exit 0 on success, 3 after a detected failure (at least one ``failed``
record), 2 for a usage error or an unusable job file; an unexpected exception exits 1 (the launcher records it).

The module top level stays light, because T1 includes interpreter start and imports (RM 9.1) and ``forkserver``
re-imports this file as ``__mp_main__`` in every worker: each measurement module is imported only inside its own
code path. Module names start with ``bench_`` so that none shadows a standard module or a package.
"""

import sys

# Measurement (or the preparation job of RM 9.6) -> module with ``run(bench: Bench) -> int``; None: not implemented.
MEASUREMENTS: dict[str, str | None] = {
    "M1": "bench_m1",  # also writes M2 in the warm job
    "M1b": "bench_m1b",
    "M3": "bench_m3",
    "M4": "bench_m4",
    "M5": "bench_m5",
    "M6": "bench_m6",
    "M4b": "bench_m4b",
    "M4c": "bench_m4c",
    "M6d": "bench_m6d",
    "M6w": "bench_m6w",
    "prep-cache": "bench_m6d",  # README 9.6: builds cache_db with the M6d file procedure
    "M6c": "bench_m6c",
    "M6c-o": "bench_m6c",
}


def run(job_path: str) -> int:
    """``bench.py run <job.json>``: one job of RM 9.3."""
    import importlib
    import os

    from bench_contract import PREP_CACHE, Bench, CheckFailed, JobError, check_gil, load_job

    try:
        t0_ns = int(os.environ["GRAPHMGR_SPIKE_T0_NS"])
        ready_fd = int(os.environ["GRAPHMGR_SPIKE_READY_FD"])
    except (KeyError, ValueError) as e:
        print(
            f"bench: GRAPHMGR_SPIKE_T0_NS and GRAPHMGR_SPIKE_READY_FD must be set by the launcher: {e}", file=sys.stderr
        )
        return 2
    try:
        job = load_job(job_path)
    except JobError as e:
        print(f"bench: {e}", file=sys.stderr)
        return 2
    bench = Bench(job, t0_ns, ready_fd)
    reason = check_gil(job.variant)
    if reason is not None:
        print(f"bench: {reason}", file=sys.stderr)
        bench.write(bench.failed(reason))
        return 3
    if job.measurement not in MEASUREMENTS:
        print(f"bench: measurement {job.measurement!r} is not a Python measurement", file=sys.stderr)
        return 2
    module = MEASUREMENTS[job.measurement]
    if module is None:
        # Placeholder until the measurement's phase. The preparation job writes no records (RM 9.6): exit 2, so the
        # launcher fails the preparation. A measurement signals ready (nothing to set up; this exercises the ready
        # signal of the contract), writes one failed record and exits 3.
        reason = f"not implemented: {job.measurement} in variant {job.variant} (FEAT feat-2-spike-py)"
        print(f"bench: {reason}", file=sys.stderr)
        if job.measurement == PREP_CACHE:
            return 2
        bench.ready()
        bench.write(bench.failed(reason))
        return 3
    measure = importlib.import_module(module)
    # The imports of the measurement must not re-enable the GIL of the free-threaded build (RM 3).
    reason = check_gil(job.variant)
    if reason is not None:
        bench.write(bench.failed(f"{reason} (after importing {module})"))
        return 3
    try:
        rc = measure.run(bench)
    except CheckFailed as e:
        print(f"bench: {e.reason}", file=sys.stderr)
        bench.write(bench.failed(e.reason, e.metric, **e.series))
        rc = 3
    if rc == 3 and bench.failed_records == 0:
        raise RuntimeError("exit code 3 needs at least one benchmark-written failed record (RM 9.3)")
    if rc == 0 and job.measurement != PREP_CACHE and bench.t_ready_ns is None:
        raise RuntimeError("no ready signal (RM 9.3)")
    return rc


def main(argv: list[str]) -> int:
    """Command-line entry point."""
    if len(argv) == 3 and argv[1] == "run":
        return run(argv[2])
    if len(argv) >= 3 and argv[1] == "check-identity":
        # Untimed byte-identity check outside the matrix (REQ-009; like scripts/check_sql.py).
        import bench_identity

        return bench_identity.main(argv[2:])
    print("usage: bench.py run <job.json>\n       bench.py check-identity <dataset_dir>...", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
