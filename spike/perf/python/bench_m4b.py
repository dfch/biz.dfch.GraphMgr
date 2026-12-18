"""M4b (reload one shard) (FEAT feat-2-spike-py, REQ-011, REQ-009; spike/perf/README.md 6.4, 9.5, 10, 12.2, 13).

Variants (README 13): ``cpython-st`` (orjson) and ``cpython-ft-st`` (stdlib ``json``), all sizes, both widths, no
series. ``data_dir`` is the run copy of the launcher (hard links, README 9.5); the shard file is changed only by
temporary file and rename, which breaks the link.

Order of one job:

1. ``writes/m4b.jsonl`` is read (untimed).
2. Setup load of ``data_dir`` (``bench_store.setup_load``: the variant's single-threaded procedure, GC off during the
   load, then ``gc.collect()``, ``gc.freeze()``, ``gc.enable()``; untimed), entity-count check.
3. Ready signal (after the setup load, before the measured operations; no ``t1``, README 12.2).
4. Per entry, untimed: the ``old`` check (the entity's current ``updated`` in the store equals the entry's ``old``,
   else ``failed``, README 6.4); the change is applied to the shard file in ``data_dir`` (README 6.4 byte
   replacement of the current file bytes, ``<shard>.tmp`` and rename). Timed (GC on): ``Store.reload_shard``: read and
   parse that shard, remove its old entities and their adjacency from all indexes (dicts keyed by edge id: O(1) per
   edge, also at hub persons), insert the new ones. Untimed after it: the entity's ``updated`` equals ``new``.
5. Records: ``reload_p50``, ``reload_p95``, ``reload_p99``, ``reload_count``.
"""

import os
import time

from bench_contract import Bench, CheckFailed

M4B_VARIANTS = ("cpython-st", "cpython-ft-st")


def check_old(store, entry: dict, label: str) -> None:
    """README 6.4: before applying a change the entity's current ``updated`` equals the entry's ``old``."""
    entity = store.entities.get(entry["id"])
    if entity is None:
        raise CheckFailed(f"old check: {label} seq {entry['seq']}: id {entry['id']} not in the store")
    if entity["updated"] != entry["old"]:
        raise CheckFailed(f"old check: {label} seq {entry['seq']}: updated {entity['updated']} != old {entry['old']}")


def check_new(store, entry: dict, label: str) -> None:
    """After the reload the entity carries the new ``updated`` value (the reload read the changed file)."""
    entity = store.entities.get(entry["id"])
    if entity is None or entity["updated"] != entry["new"]:
        got = None if entity is None else entity["updated"]
        raise CheckFailed(f"reload check: {label} seq {entry['seq']}: updated {got} != new {entry['new']}")


def apply_change(data_dir: str, entry: dict) -> None:
    """README 6.4, 9.5: replace ``"updated":"<old>"`` in the entity's line of the current shard bytes, write
    ``<shard>.tmp`` and rename it over the shard (untimed in M4b)."""
    from bench_m3 import expected_after

    path = os.path.join(data_dir, entry["shard"])
    with open(path, "rb") as fh:
        data = expected_after(fh.read(), entry)
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.rename(tmp, path)


def run(bench: Bench) -> int:
    """One M4b job."""
    from bench_m3 import read_list
    from bench_store import setup_load

    job = bench.job
    if job.variant not in M4B_VARIANTS:
        bench.write(bench.failed(f"M4b is not measured in variant {job.variant} (README 13)"))
        return 3
    entries = read_list(job.dataset_dir, "m4b.jsonl")
    parser = job.parser
    data_dir = job.data_dir

    store = setup_load(data_dir, bench)
    bench.ready()

    clock = time.monotonic_ns
    durations = []
    for entry in entries:
        check_old(store, entry, "m4b")
        apply_change(data_dir, entry)
        rel = entry["shard"]
        t = clock()
        store.reload_shard(data_dir, rel, parser)
        durations.append(clock() - t)
        check_new(store, entry, "m4b")

    bench.write(*bench.latency("reload", durations))
    return 0
