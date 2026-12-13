"""M4 (change detection), both parts (FEAT feat-2-spike-py, REQ-006; spike/perf/README.md 9.2, 10, 12.2, 13).

Both parts use ``measurement`` = ``M4``; the variant tells them apart (README 13). ``params.parser`` is null.
``data_dir`` is the dataset itself (M4 does not write). The known shard file list (README 4.6) is taken once, untimed,
before the ready signal (ready after the setup, before the measured operations; no ``t1``). GC stays on (no load).

- Part (s), ``cpython-st``, no series (warm by definition: the launcher pre-reads the shards, ``params.cache`` null):
  1 000 stat sweeps, each ``os.stat`` of every file of the list keeping ``(st_size, st_mtime_ns)``, each sweep timed
  (``stat_sweep_*``); then 100 XXH3-64 hashes of the median shard (all shard files sorted by size, then path; index
  ``floor(n/2)``; sizes from an untimed stat), each timed from opening the file to the digest (``hash_one_*``); and
  ``shard_files`` (files in the list).
- Part (h), ``cpython-pp`` and ``cpython-ft-tp``, cache ``cold`` and ``warm`` (the launcher evicts or pre-reads):
  one XXH3-64 hash sweep over all shard files with exactly ``P`` workers: ``cpython-pp`` a ``multiprocessing`` pool of
  ``P`` processes with the ``forkserver`` start method, ``cpython-ft-tp`` a thread pool of ``P`` threads, each over
  the contiguous chunks of the load (``bench_store.chunks``). ``hash_sweep`` is the wall time from before the pool is
  started (pool start-up included, decision 11) until the parent holds every file's digest; the pool is shut down
  after it, untimed. ``hash_bytes`` is the number of bytes hashed (it must equal the sum of the file sizes).
"""

import os

from bench_contract import Bench, CheckFailed
from bench_store import chunks, shard_files

STAT_SWEEPS = 1000
HASH_ONE = 100
PART_S = ("cpython-st",)
PART_H = ("cpython-pp", "cpython-ft-tp")


def hash_file(path: str) -> tuple[int, int]:
    """(XXH3-64 digest, bytes) of one file, read whole (shards are at most a few MB)."""
    import xxhash

    with open(path, "rb", buffering=0) as fh:
        data = fh.readall()
    return xxhash.xxh3_64_intdigest(data), len(data)


def hash_task(task: tuple[int, list[str]]) -> tuple[int, list[int], int]:
    """Hash a chunk of files (pool process or thread): ``(index, digests, bytes)``."""
    index, paths = task
    digests, total = [], 0
    for p in paths:
        d, n = hash_file(p)
        digests.append(d)
        total += n
    return index, digests, total


def part_s(bench: Bench, paths: list[str]) -> list[dict]:
    """Part (s): stat sweeps and median-shard hashes, single-threaded."""
    import time

    import xxhash

    sizes = [(os.stat(p).st_size, p) for p in paths]
    median = sorted(sizes)[len(sizes) // 2][1]
    clock, stat = time.monotonic_ns, os.stat
    bench.ready()

    sweeps = []
    known: list[tuple[int, int]] = []
    for _ in range(STAT_SWEEPS):
        t = clock()
        known = [(s.st_size, s.st_mtime_ns) for s in map(stat, paths)]
        sweeps.append(clock() - t)
    if len(known) != len(paths):
        raise CheckFailed(f"stat sweep: {len(known)} results for {len(paths)} files", parser=None)

    digest = xxhash.xxh3_64_intdigest
    hashes, digests = [], set()
    for _ in range(HASH_ONE):
        t = clock()
        with open(median, "rb", buffering=0) as fh:
            d = digest(fh.readall())
        hashes.append(clock() - t)
        digests.add(d)
    if len(digests) != 1:
        raise CheckFailed(f"hash one: the median shard {median} gave {len(digests)} different digests", parser=None)

    return [
        *bench.latency("stat_sweep", sweeps, parser=None),
        *bench.latency("hash_one", hashes, parser=None),
        bench.record("shard_files", len(paths), "count", parser=None),
    ]


def part_h(bench: Bench, paths: list[str]) -> list[dict]:
    """Part (h): one parallel hash sweep with ``P`` processes (``cpython-pp``) or threads (``cpython-ft-tp``)."""
    import time

    import xxhash  # noqa: F401  (imported before the timing, like the parser in M1; workers import it themselves)

    job = bench.job
    P = job.parallelism
    expected_bytes = sum(os.stat(p).st_size for p in paths)
    tasks = list(enumerate(chunks(paths, P)))
    clock = time.monotonic_ns
    if job.variant == "cpython-pp":
        import multiprocessing
        import multiprocessing.pool

        ctx = multiprocessing.get_context("forkserver")
        bench.ready()
        t = clock()
        pool = ctx.Pool(P)
        results = list(pool.imap_unordered(hash_task, tasks))
        sweep_ns = clock() - t
        pool.close()
        pool.join()
    else:
        from concurrent.futures import ThreadPoolExecutor

        bench.ready()
        t = clock()
        tpool = ThreadPoolExecutor(max_workers=P)
        results = list(tpool.map(hash_task, tasks))
        sweep_ns = clock() - t
        tpool.shutdown(wait=True)

    results.sort(key=lambda r: r[0])
    digests = [d for r in results for d in r[1]]
    hashed = sum(r[2] for r in results)
    if len(digests) != len(paths) or hashed != expected_bytes:
        raise CheckFailed(
            f"hash sweep: {len(digests)} digests for {len(paths)} files, {hashed} bytes hashed, {expected_bytes} expected",
            parser=None,
        )
    return [
        bench.record("hash_sweep", round(sweep_ns / 1e6, 3), "ms", parser=None),
        bench.record("hash_bytes", hashed, "bytes", parser=None),
    ]


def run(bench: Bench) -> int:
    """One M4 job: part (s) in ``cpython-st``, part (h) in ``cpython-pp`` and ``cpython-ft-tp``."""
    job = bench.job
    if job.variant not in PART_S + PART_H:
        bench.write(bench.failed(f"M4 is not measured in variant {job.variant} (README 13)", parser=None))
        return 3
    if (job.variant in PART_S) != (job.cache is None):
        bench.write(
            bench.failed(
                f"M4 {job.variant}: cache {job.cache} (README 13: part (s) none, part (h) cold, warm)", parser=None
            )
        )
        return 3
    paths = [os.path.join(job.data_dir, rel) for rel in shard_files(job.data_dir)]
    records = part_s(bench, paths) if job.variant in PART_S else part_h(bench, paths)
    bench.write(*records)
    return 0
