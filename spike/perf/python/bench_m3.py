"""M3 (single write) and the byte-identity check (FEAT feat-2-spike-py, REQ-005, REQ-009; spike/perf/README.md 5, 6.4,
6.5, 9.4, 9.5, 10, 12.2).

Variants (README 13): ``cpython-st`` (orjson) and ``cpython-ft-st`` (stdlib ``json`` with compact separators); the
setup loads use the single-threaded procedure of the variant (``bench_store.load``). The launcher creates both run
copies (``data_dir`` = ``<work_dir>/data/`` and ``<work_dir>/data-fsync/``, hard links to the dataset's shards); the
benchmark creates no copies and writes only by temporary file and rename, which breaks the link (README 9.5).

Order of one job:

1. Setup load of ``data_dir`` (untimed; GC policy of setup loads: off during the load, then ``gc.collect()``,
   ``gc.freeze()``, ``gc.enable()``), entity-count check.
2. Run 1 only: byte-identity check (README 9.4, 6.5): every shard of ``samples/byte-identity.txt``, serialized from
   the store, equals the dataset's file bytes.
3. Ready signal (after the setup load, before the measured operations; no ``t1``, README 12.2).
4. Series ``fsync`` = false: every entry of ``writes/m3-nofsync.jsonl`` on ``data_dir``.
5. The store is released (``gc.unfreeze()``, references dropped, ``gc.collect()``), then a fresh setup load of
   ``<work_dir>/data-fsync/`` with the same policy and count check.
6. Series ``fsync`` = true: every entry of ``writes/m3-fsync.jsonl`` on ``<work_dir>/data-fsync/``.
7. Records: ``write_p50``, ``write_p95``, ``write_p99``, ``write_count`` per ``fsync`` × ``kind`` (16 records).

One write (README 10): untimed, the ``old`` check (the entity's current ``updated`` equals the entry's ``old``, else
``failed``, README 6.4); timed from before the mutation: set ``updated`` to ``new``, serialize the entity's whole
shard (entities in file order), write it to ``<shard>.tmp`` in the same directory, with fsync ``fsync`` the
temporary file, ``rename`` it over the shard, with fsync open, ``fsync`` and close the shard's directory; the timing
ends after the rename (with fsync after the directory fsync). For the first 10 entries of each series, untimed: the
expected bytes (README 6.4: the bytes after all earlier writes of the job to that shard, the first write starting
from the original bytes, read from ``dataset_dir``) are computed before the write, and the written file must equal
them after it, else ``failed``. Every failed check writes one ``failed`` record (metric ``run``) and exits 3 without
timings.
"""

import gc
import os
import sys
import time

from bench_contract import Bench, CheckFailed
from bench_store import check_counts, load, serializer_of, settle_gc

M3_VARIANTS = ("cpython-st", "cpython-ft-st")
# README 6.4, 10: the lists, in the order they are applied, with their fsync series value and run copy.
SERIES = (("m3-nofsync.jsonl", False), ("m3-fsync.jsonl", True))
FSYNC_COPY = "data-fsync"
CHECKED_WRITES = 10  # README 9.4: the first 10 shards written are checked against the expected bytes
SAMPLES = os.path.join("samples", "byte-identity.txt")


def setup_load(data_dir: str, bench: Bench):  # returns the Store
    """Untimed setup load (README 10) with the GC policy of setup loads, then the entity-count check (REQ-009)."""
    gc.disable()
    loaded = load(data_dir, bench.job.variant, bench.job.parallelism)
    loaded.shutdown()
    settle_gc()
    gc.enable()
    reason = check_counts(loaded.store, bench.job.dataset_dir)
    if reason is not None:
        raise CheckFailed(f"{reason} (setup load of {data_dir})")
    return loaded.store


def read_list(dataset_dir: str, name: str) -> list[dict]:
    """A write list of README 6.4 (parsed with the stdlib, untimed)."""
    import json

    with open(os.path.join(dataset_dir, "writes", name), "rb") as fh:
        return [json.loads(line) for line in fh.read().splitlines()]


def check_identity(store, dataset_dir: str, relpaths: list[str], serialize) -> str | None:
    """Byte-identity check (README 9.4, 5): each shard serialized from memory equals the file bytes; the first
    mismatch, else None."""
    for rel in relpaths:
        items = store.shards.get(rel)
        if items is None:
            return f"byte identity: {rel} is not a shard of the store"
        with open(os.path.join(dataset_dir, rel), "rb") as fh:
            want = fh.read()
        got = serialize(items)
        if got != want:
            return f"byte identity: {rel} differs ({first_difference(got, want)})"
    return None


def first_difference(got: bytes, want: bytes) -> str:
    """Where two shard byte strings first differ: line number and both lines (shortened)."""
    a, b = got.split(b"\n"), want.split(b"\n")
    for i, (x, y) in enumerate(zip(a, b, strict=False)):
        if x != y:
            return f"line {i + 1}: serialized {x[:200]!r} != file {y[:200]!r}"
    return f"{len(a)} != {len(b)} lines"


def expected_after(before: bytes, entry: dict) -> bytes:
    """README 6.4: ``before`` with the substring ``"updated":"<old>"`` of the entry's line replaced by ``new``."""
    key = f'{{"id":"{entry["id"]}",'.encode()
    start = 0 if before.startswith(key) else before.find(b"\n" + key) + 1
    if start == 0 and not before.startswith(key):
        raise CheckFailed(f"write check: seq {entry['seq']}: id {entry['id']} has no line in {entry['shard']}")
    end = before.index(b"\n", start)
    old = f'"updated":"{entry["old"]}"'.encode()
    line = before[start:end]
    if line.count(old) != 1:
        raise CheckFailed(f"write check: seq {entry['seq']}: old value not found once in its line of {entry['shard']}")
    return before[:start] + line.replace(old, f'"updated":"{entry["new"]}"'.encode()) + before[end:]


def apply_series(bench: Bench, store, data_dir: str, entries: list[dict], fsync: bool, serialize) -> dict:
    """Apply one write list (README 10, M3); per ``kind`` the operation durations in ns."""
    dataset_dir = bench.job.dataset_dir
    entities, shards = store.entities, store.shards
    durations: dict[str, list[int]] = {"node": [], "edge": []}
    expected: dict[str, bytes] = {}  # shard -> bytes after the job's earlier checked writes to it
    label = "m3-fsync" if fsync else "m3-nofsync"
    clock = time.monotonic_ns
    for n, entry in enumerate(entries):
        # Untimed: the old check (README 6.4) and, for the first entries, the expected bytes.
        rel = entry["shard"]
        entity = entities.get(entry["id"])
        if entity is None:
            raise CheckFailed(f"old check: {label} seq {entry['seq']}: id {entry['id']} not in the store")
        if entity["updated"] != entry["old"]:
            raise CheckFailed(
                f"old check: {label} seq {entry['seq']}: updated {entity['updated']} != old {entry['old']}"
            )
        checked = n < CHECKED_WRITES
        if checked:
            before = expected.get(rel)
            if before is None:
                with open(os.path.join(dataset_dir, rel), "rb") as fh:
                    before = fh.read()
            expected[rel] = expected_after(before, entry)
        path = os.path.join(data_dir, rel)
        tmp = path + ".tmp"
        items = shards[rel]
        new = entry["new"]

        t = clock()
        entity["updated"] = new
        data = serialize(items)
        with open(tmp, "wb") as fh:
            fh.write(data)
            if fsync:
                fh.flush()
                os.fsync(fh.fileno())
        os.rename(tmp, path)
        if fsync:
            dfd = os.open(os.path.dirname(path), os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dfd)
            finally:
                os.close(dfd)
        durations[entry["kind"]].append(clock() - t)

        if checked:
            with open(path, "rb") as fh:
                written = fh.read()
            if written != expected[rel]:
                raise CheckFailed(
                    f"write check: {label} seq {entry['seq']}: {rel} differs from the expected bytes of README 6.4 "
                    f"({first_difference(written, expected[rel])})"
                )
    return durations


def run(bench: Bench) -> int:
    """One M3 job."""
    job = bench.job
    if job.variant not in M3_VARIANTS:
        bench.write(bench.failed(f"M3 is not measured in variant {job.variant} (README 13)"))
        return 3
    fsync_dir = os.path.join(job.work_dir, FSYNC_COPY)
    if not os.path.isdir(os.path.join(fsync_dir, "nodes")):
        raise CheckFailed(f"M3 needs the second run copy {fsync_dir} (README 9.5, created by the launcher)")
    serialize = serializer_of(job.parser)
    lists = [(read_list(job.dataset_dir, name), fsync) for name, fsync in SERIES]

    store = setup_load(job.data_dir, bench)
    if job.run == 1:
        with open(os.path.join(job.dataset_dir, SAMPLES), "rb") as fh:
            samples = fh.read().decode("ascii").splitlines()
        reason = check_identity(store, job.dataset_dir, samples, serialize)
        if reason is not None:
            raise CheckFailed(f"{reason} (serializer {job.parser})")
        print(
            f"bench: byte identity: {len(samples)} sample shards identical (serializer {job.parser})", file=sys.stderr
        )
    bench.ready()

    results = []
    for (entries, fsync), data_dir in zip(lists, (job.data_dir, fsync_dir), strict=True):
        if fsync:
            # Release the store of the m3-nofsync series, then a fresh setup load of the fsync copy (README 6.4).
            gc.unfreeze()
            del store
            gc.collect()
            store = setup_load(data_dir, bench)
        results.append((fsync, apply_series(bench, store, data_dir, entries, fsync, serialize)))

    records = []
    for fsync, durations in results:
        for kind in ("node", "edge"):
            records += bench.latency("write", durations[kind], fsync=fsync, kind=kind)
    bench.write(*records)
    return 0
