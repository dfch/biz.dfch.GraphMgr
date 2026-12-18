"""M1 (load, cold and warm) and M2 (memory after load, warm job only) (FEAT feat-2-spike-py, REQ-003, REQ-014,
REQ-016; spike/perf/README.md 10, 12.2).

Order of one job:

1. ``gc.disable()``; load all shards of ``data_dir`` in the variant's way (``bench_store.load``): parse phase, then
   index phase.
2. Ready signal right after the index phase (one clock read; ``t1`` and the end of ``load_phase`` come from it).
3. Untimed for M1: pool shutdown (``cpython-pp``, ``cpython-ft-tp``), ``gc.collect()`` and ``gc.freeze()``
   (``post_load_gc``), ``VmRSS`` (``rss``), then ``gc.enable()`` (Design Notes "GC policy"; the same in the cold job,
   which writes no M2 records).
4. Entity-count check (REQ-009); a mismatch writes ``failed`` records (M1, and M2 in the warm job) and exits 3.
5. Records: M1 ``t1``, ``parse_phase``, ``index_phase``, ``load_phase``, ``entities`` (``cpython-pp`` also
   ``worker_parse_sum``); in the warm job M2 ``rss`` and ``post_load_gc`` with ``measurement`` = ``M2``.
"""

import gc
import sys

from bench_contract import Bench, ms, vm_rss_bytes
from bench_store import check_counts, load, settle_gc


def run(bench: Bench) -> int:
    """One M1 job (M1 measures in every variant of the plan's variant table except the SQLite ones)."""
    job = bench.job
    if job.variant in ("sqlite-mem", "sqlite-file"):
        bench.write(bench.failed(f"M1 is not measured in variant {job.variant} (README 13)"))
        return 3
    warm = job.cache == "warm"

    gc.disable()
    loaded = load(job.data_dir, job.variant, job.parallelism)
    t_ready = bench.ready()

    loaded.shutdown()
    post_load_gc_ns = settle_gc()
    rss = vm_rss_bytes()
    gc.enable()

    store = loaded.store
    reason = check_counts(store, job.dataset_dir)
    if reason is not None:
        print(f"bench: {reason}", file=sys.stderr)
        records = [bench.failed(reason)]
        if warm:
            records.append(bench.failed(reason, measurement="M2"))
        bench.write(*records)
        return 3

    records = [
        bench.record("t1", bench.t1_ms(), "ms"),
        bench.record("parse_phase", ms(loaded.t_parsed_ns - loaded.t_start_ns), "ms"),
        bench.record("index_phase", ms(loaded.t_indexed_ns - loaded.t_parsed_ns), "ms"),
        bench.record("load_phase", ms(t_ready - loaded.t_start_ns), "ms"),
        bench.record("entities", len(store.entities), "count"),
    ]
    if loaded.worker_parse_ns is not None:
        records.append(bench.record("worker_parse_sum", ms(loaded.worker_parse_ns), "ms"))
    if warm:
        records.append(bench.record("rss", rss, "bytes", measurement="M2"))
        records.append(bench.record("post_load_gc", ms(post_load_gc_ns), "ms", measurement="M2"))
    bench.write(*records)
    return 0
