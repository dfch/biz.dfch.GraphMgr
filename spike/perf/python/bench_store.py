"""JSONL loader and in-memory store of the Python benchmark (FEAT feat-2-spike-py, REQ-002; spike/perf/README.md 10).

Store (README 10): entities by id, outgoing and incoming adjacency per node, ids by type, entities per shard in file
order. Entities stay the dicts the parser returns (ids and timestamps as strings); adjacency per node is a dict keyed
by edge id with the value ``(edge type, neighbour id)``, so a later shard reload (M4b) removes an edge in O(1) and
``hop2``/``hop3`` filter on the type without a lookup. ``cpython-st-slots`` (REQ-014) keeps ``__slots__`` objects
with ids as 128-bit ``int`` instead, in the same structure.

Load (``load``), in the variants of the plan's Design Notes; every parallel step uses exactly ``P`` workers:

- ``cpython-st``, ``cpython-st-json``, ``cpython-st-slots``, ``cpython-ft-st``: one thread parses shard by shard.
- ``cpython-pp``: a ``multiprocessing`` pool of ``P`` processes with the ``forkserver`` start method (set
  explicitly); the pool is started inside the parse phase, workers disable GC in their initializer, parse chunks of
  shards and return them pickled; the parent unpickles them (result thread of the pool).
- ``cpython-ft-tp``: a thread pool of ``P`` threads on the free-threaded build, same chunks.

Parse phase: from listing and opening the first shard file until the parent holds all parsed shards. Index phase:
building the global indexes from the parsed shards in file order (in the parallel variants the parent's merge). The
per-shard parse function (``parse_shard``) runs in the parent, in the pool processes and in the pool threads alike;
M1b (``bench_m1b``) passes its own chunk task to ``load``, which calls ``parse_shard`` and validates each shard right
after parsing it (GC toggled per shard), in the same places.

The caller owns the GC policy (Design Notes "GC policy"): ``gc.disable()`` before ``load``; after the ready signal
``Load.shutdown()`` (pool shutdown), then ``settle_gc()`` (``gc.collect()``, ``gc.freeze()``), then ``gc.enable()``.
Module top level stays light (imported by every ``forkserver`` worker); the parser is imported on first use.
"""

import os
import time

NODES = "nodes"
EDGES = "edges"
# Chunks per worker in the parallel variants (load balance over shards of different sizes; fewer chunks pickle
# fewer, larger results).
CHUNKS_PER_WORKER = 4
PARALLEL_VARIANTS = ("cpython-pp", "cpython-ft-tp")
SLOTS_VARIANT = "cpython-st-slots"
JSON_PARSER_VARIANTS = ("cpython-ft-st", "cpython-ft-tp", "cpython-st-json")


def parser_of(variant: str) -> str:
    """``json`` (stdlib) or ``orjson``, as ``params.parser`` of the variant (README 3, 12.1)."""
    return "json" if variant in JSON_PARSER_VARIANTS else "orjson"


# -- entities of cpython-st-slots (REQ-014) ------------------------------------------------------------------------


def uuid_int(s: str) -> int:
    """A canonical lowercase UUID string as a 128-bit integer."""
    return int(s.replace("-", ""), 16)


class Node:
    """A node with ``__slots__`` and an ``int`` id (``cpython-st-slots``); optional keys absent are None."""

    __slots__ = ("attrs", "created", "description", "id", "name", "ref", "schema_version", "type", "updated")

    def __init__(self, d: dict) -> None:
        self.id = uuid_int(d["id"])
        self.type = d["type"]
        self.schema_version = d["schema_version"]
        self.created = d["created"]
        self.updated = d["updated"]
        self.name = d["name"]
        self.description = d.get("description")
        self.ref = d.get("ref")
        self.attrs = d["attrs"]


class Edge:
    """An edge with ``__slots__`` and ``int`` ids (``cpython-st-slots``)."""

    __slots__ = ("attrs", "created", "directed", "dst", "id", "schema_version", "src", "type", "updated")

    def __init__(self, d: dict) -> None:
        self.id = uuid_int(d["id"])
        self.type = d["type"]
        self.src = uuid_int(d["src"])
        self.dst = uuid_int(d["dst"])
        self.directed = d["directed"]
        self.schema_version = d["schema_version"]
        self.created = d["created"]
        self.updated = d["updated"]
        self.attrs = d["attrs"]


# -- parsing (parent, pool processes, pool threads) ----------------------------------------------------------------


def loads_of(parser: str):  # returns the loads function of the parser
    """The ``loads`` function of a parser name; imported on first use (README 9.1: imports count in T1)."""
    if parser == "orjson":
        import orjson

        return orjson.loads
    import json

    return json.loads


def serializer_of(parser: str):  # returns a function: list of entity dicts -> shard bytes
    """The shard serializer of a parser name (README 5; Design Notes "Implementation notes"; REQ-009).

    One compact JSON line per entity in the key order of the parsed dict, ``\\n`` after every line: orjson's default
    output (``OPT_APPEND_NEWLINE``) or stdlib ``json`` with the separators ``,`` and ``:`` (``ensure_ascii`` stays on;
    the data is printable ASCII, so only ``"`` and ``\\`` are escaped by both). Imported on first use.
    """
    if parser == "orjson":
        import orjson

        dumps, opt = orjson.dumps, orjson.OPT_APPEND_NEWLINE

        def serialize_orjson(items: list) -> bytes:
            return b"".join([dumps(e, option=opt) for e in items])

        return serialize_orjson
    import json

    encode = json.JSONEncoder(separators=(",", ":")).encode

    def serialize_json(items: list) -> bytes:
        return ("\n".join(map(encode, items)) + "\n").encode("ascii")

    return serialize_json


def shard_files(data_dir: str) -> list[str]:
    """The known shard file list (README 4.6): ``nodes/*.jsonl`` then ``edges/*.jsonl``, each in name order."""
    files = []
    for kind in (NODES, EDGES):
        names = sorted(n for n in os.listdir(os.path.join(data_dir, kind)) if n.endswith(".jsonl"))
        files.extend(f"{kind}/{n}" for n in names)
    return files


def parse_shard(data_dir: str, relpath: str, parser: str, slots: bool = False) -> list:
    """Read one shard and parse its lines in file order: the parsed dicts (or slot objects)."""
    with open(os.path.join(data_dir, relpath), "rb") as fh:
        data = fh.read()
    loads = loads_of(parser)
    if parser == "json":
        lines = data.decode("utf-8").split("\n")
    else:
        lines = data.split(b"\n")
    if lines and not lines[-1]:
        lines.pop()
    items = list(map(loads, lines))
    if slots:
        cls = Node if relpath.startswith(NODES) else Edge
        items = list(map(cls, items))
    return items


def parse_task(task: tuple) -> tuple[int, list[tuple[str, list]], int]:
    """Parse a chunk of shards (pool process or thread): ``(index, [(relpath, items)], parse_ns)``.

    ``task`` is ``(index, data_dir, relpaths, parser, slots)``; ``parse_ns`` is the task's own wall time from opening
    its first shard to the last parsed line (the summand of ``worker_parse_sum``, without pickling).
    """
    index, data_dir, relpaths, parser, slots = task
    t = time.monotonic_ns()
    out = [(rel, parse_shard(data_dir, rel, parser, slots)) for rel in relpaths]
    return index, out, time.monotonic_ns() - t


def init_worker() -> None:
    """Initializer of every ``cpython-pp`` pool process: GC off while parsing (Design Notes "GC policy")."""
    import gc

    gc.disable()


def chunks(files: list[str], parallelism: int) -> list[list[str]]:
    """Contiguous chunks of the shard list, ``CHUNKS_PER_WORKER`` per worker (fewer if there are fewer files)."""
    n = max(1, min(len(files), CHUNKS_PER_WORKER * parallelism))
    size, rest = divmod(len(files), n)
    out, start = [], 0
    for i in range(n):
        end = start + size + (1 if i < rest else 0)
        out.append(files[start:end])
        start = end
    return out


# -- store ---------------------------------------------------------------------------------------------------------


class Store:
    """The in-memory store of README 10 over parsed dicts (all variants except ``cpython-st-slots``).

    - ``entities``: id -> entity
    - ``out``, ``inc``: node id -> {edge id: (edge type, neighbour id)}, created on the first edge of the node
    - ``by_type``: type -> set of ids
    - ``shards``: shard path relative to the data directory (``nodes/0a3.jsonl``) -> entities in file order
    """

    __slots__ = ("by_type", "entities", "inc", "out", "shards")

    def __init__(self) -> None:
        self.entities: dict = {}
        self.out: dict = {}
        self.inc: dict = {}
        self.by_type: dict = {}
        self.shards: dict[str, list] = {}

    def add_shard(self, relpath: str, items: list) -> None:
        """Index one parsed shard (file order kept)."""
        self.shards[relpath] = items
        entities, by_type = self.entities, self.by_type
        if relpath.startswith(NODES):
            for e in items:
                i = e["id"]
                entities[i] = e
                t = e["type"]
                ids = by_type.get(t)
                if ids is None:
                    ids = by_type[t] = set()
                ids.add(i)
            return
        out, inc = self.out, self.inc
        for e in items:
            i, t, src, dst = e["id"], e["type"], e["src"], e["dst"]
            entities[i] = e
            ids = by_type.get(t)
            if ids is None:
                ids = by_type[t] = set()
            ids.add(i)
            adj = out.get(src)
            if adj is None:
                adj = out[src] = {}
            adj[i] = (t, dst)
            adj = inc.get(dst)
            if adj is None:
                adj = inc[dst] = {}
            adj[i] = (t, src)

    def unindex(self, relpath: str, items: list) -> None:
        """Remove the entities of one shard and their adjacency from ``entities``, ``by_type``, ``out`` and ``inc``
        (M4b, M6c-o; README 10); ``shards`` is left to the caller.

        Adjacency is keyed by edge id, so removing an edge is O(1), also at hub nodes; an adjacency dict that
        becomes empty is dropped, so the store equals a fresh load. Nodes keep their adjacency (it belongs to the
        edges, which live in edge shards).
        """
        entities, by_type = self.entities, self.by_type
        if relpath.startswith(NODES):
            for e in items:
                i = e["id"]
                del entities[i]
                by_type[e["type"]].discard(i)
            return
        out, inc = self.out, self.inc
        for e in items:
            i, src, dst = e["id"], e["src"], e["dst"]
            del entities[i]
            by_type[e["type"]].discard(i)
            adj = out[src]
            del adj[i]
            if not adj:
                del out[src]
            adj = inc[dst]
            del adj[i]
            if not adj:
                del inc[dst]

    def reload_shard(self, data_dir: str, relpath: str, parser: str) -> None:
        """The M4b reload of README 10: read and parse the shard, remove its old entities and their adjacency from
        all indexes, insert the new ones. An existing shard keeps its position in ``shards`` (file order)."""
        items = parse_shard(data_dir, relpath, parser)
        old = self.shards.get(relpath)
        if old:
            self.unindex(relpath, old)
        self.add_shard(relpath, items)

    def counts(self) -> dict[str, object]:
        """Entity counts as compared with ``expected/counts.json`` (README 6.6): nodes, edges, per type."""
        node_types: dict[str, int] = {}
        edge_types: dict[str, int] = {}
        nodes = edges = 0
        for relpath, items in self.shards.items():
            is_node = relpath.startswith(NODES)
            per = node_types if is_node else edge_types
            for e in items:
                t = self.type_of(e)
                per[t] = per.get(t, 0) + 1
            if is_node:
                nodes += len(items)
            else:
                edges += len(items)
        return {"nodes": nodes, "edges": edges, "node_types": node_types, "edge_types": edge_types}

    @staticmethod
    def type_of(e: dict) -> str:
        """The entity's type."""
        return e["type"]


class SlotStore(Store):
    """The store of ``cpython-st-slots``: the same structure over ``Node``/``Edge`` objects with ``int`` ids."""

    __slots__ = ()

    def add_shard(self, relpath: str, items: list) -> None:
        """Index one parsed shard of slot objects (file order kept)."""
        self.shards[relpath] = items
        entities, by_type = self.entities, self.by_type
        is_edge = not relpath.startswith(NODES)
        out, inc = self.out, self.inc
        for e in items:
            i, t = e.id, e.type
            entities[i] = e
            ids = by_type.get(t)
            if ids is None:
                ids = by_type[t] = set()
            ids.add(i)
            if is_edge:
                src, dst = e.src, e.dst
                adj = out.get(src)
                if adj is None:
                    adj = out[src] = {}
                adj[i] = (t, dst)
                adj = inc.get(dst)
                if adj is None:
                    adj = inc[dst] = {}
                adj[i] = (t, src)

    @staticmethod
    def type_of(e: Node | Edge) -> str:
        """The entity's type."""
        return e.type


# -- load ----------------------------------------------------------------------------------------------------------


class Load:
    """One load: the store, the phase clock reads (``CLOCK_MONOTONIC`` ns) and the pool to shut down after ready."""

    __slots__ = ("extras", "pool", "store", "t_indexed_ns", "t_parsed_ns", "t_start_ns", "worker_parse_ns")

    def __init__(self) -> None:
        self.store: Store = Store()
        self.t_start_ns = 0
        self.t_parsed_ns = 0
        self.t_indexed_ns = 0
        self.worker_parse_ns: int | None = None
        self.extras: list = []  # per-chunk results of an M1b task, in chunk order
        self.pool: object | None = None

    def shutdown(self) -> None:
        """Shut the worker pool down (``cpython-pp``: processes; ``cpython-ft-tp``: threads); no-op otherwise."""
        pool, self.pool = self.pool, None
        if pool is None:
            return
        if hasattr(pool, "join"):  # multiprocessing.pool.Pool
            pool.close()
            pool.join()
        else:  # concurrent.futures.ThreadPoolExecutor
            pool.shutdown(wait=True)


def load(
    data_dir: str,
    variant: str,
    parallelism: int,
    task=None,  # per-chunk task function (default parse_task); M1b passes its parse-and-validate task
    task_extra: tuple = (),
    initializer=init_worker,
    initargs: tuple = (),
    pool_gc: bool = False,
) -> Load:
    """Load all shards of ``data_dir`` into a new store in the variant's way (module docstring).

    Imports of the variant (parser, pool modules) happen before the parse phase starts; the pool itself is started
    inside it (README 10, M1). The pool of a parallel variant stays alive: the caller shuts it down after ready.

    M1 uses the defaults. M1b (``bench_m1b``) passes ``task``, a function of the task tuple
    ``(index, data_dir, relpaths, parser, slots, *task_extra)`` that returns ``(index, [(relpath, items)], parse_ns,
    extra)`` (``extra`` is kept in ``Load.extras`` in chunk order), runs it in the parent in the single-threaded
    variants, and its own pool ``initializer``/``initargs`` in ``cpython-pp``. ``pool_gc`` (``cpython-ft-tp`` M1b):
    the main thread enables GC for the thread-pool stage and disables it again before the index phase.
    """
    parser = parser_of(variant)
    slots = variant == SLOTS_VARIANT
    result = Load()
    task_fn = parse_task if task is None else task
    if slots:
        result.store = SlotStore()
    if variant == "cpython-pp":
        import multiprocessing
        import multiprocessing.pool  # before the parse phase, like the parser in the other variants

        ctx = multiprocessing.get_context("forkserver")
        result.t_start_ns = time.monotonic_ns()
        files = shard_files(data_dir)
        tasks = [(i, data_dir, c, parser, slots, *task_extra) for i, c in enumerate(chunks(files, parallelism))]
        pool = ctx.Pool(parallelism, initializer=initializer, initargs=initargs)
        result.pool = pool
        parsed = sorted(pool.imap_unordered(task_fn, tasks), key=lambda r: r[0])
    elif variant == "cpython-ft-tp":
        import gc
        from concurrent.futures import ThreadPoolExecutor

        loads_of(parser)
        result.t_start_ns = time.monotonic_ns()
        files = shard_files(data_dir)
        tasks = [(i, data_dir, c, parser, slots, *task_extra) for i, c in enumerate(chunks(files, parallelism))]
        pool = ThreadPoolExecutor(max_workers=parallelism)
        result.pool = pool
        if pool_gc:
            gc.enable()
        parsed = list(pool.map(task_fn, tasks))
        if pool_gc:
            gc.disable()
    else:
        loads_of(parser)
        result.t_start_ns = time.monotonic_ns()
        files = shard_files(data_dir)
        if task is None:
            parsed = [(0, [(rel, parse_shard(data_dir, rel, parser, slots)) for rel in files], 0)]
        else:
            parsed = [task_fn((0, data_dir, files, parser, slots, *task_extra))]
    result.t_parsed_ns = time.monotonic_ns()
    if variant == "cpython-pp":
        result.worker_parse_ns = sum(p[2] for p in parsed)
    if task is not None:
        result.extras = [p[3] for p in parsed]
    store = result.store
    for p in parsed:
        for relpath, items in p[1]:
            store.add_shard(relpath, items)
    del parsed
    result.t_indexed_ns = time.monotonic_ns()
    return result


def settle_gc() -> int:
    """``gc.collect()`` and ``gc.freeze()`` after a load (Design Notes "GC policy"); their wall time in ns.

    GC stays disabled; the caller enables it after reading what it needs (M2: ``VmRSS``).
    """
    import gc

    t = time.monotonic_ns()
    gc.collect()
    gc.freeze()
    return time.monotonic_ns() - t


def check_counts(store: Store, dataset_dir: str) -> str | None:
    """Entity-count check (REQ-009, README 9.4, 6.6), outside every timed region: the mismatch, or None.

    Compares ``nodes``, ``edges``, ``node_types`` and ``edge_types`` with ``expected/counts.json`` and the number of
    distinct ids with ``nodes + edges`` (a duplicate id would hide an entity).
    """
    import json

    with open(os.path.join(dataset_dir, "expected", "counts.json"), "rb") as fh:
        expected = json.loads(fh.read())
    actual = store.counts()
    diffs = [f"{k} {actual[k]} != expected {expected[k]}" for k in ("nodes", "edges") if actual[k] != expected[k]]
    for k in ("node_types", "edge_types"):
        got, want = actual[k], expected[k]
        diffs += [f"{k}.{t} {got.get(t)} != expected {want.get(t)}" for t in sorted(set(got) | set(want))
                  if got.get(t) != want.get(t)]  # fmt: skip
    if len(store.entities) != actual["nodes"] + actual["edges"]:
        diffs.append(f"distinct ids {len(store.entities)} != nodes + edges {actual['nodes'] + actual['edges']}")
    if not diffs:
        return None
    return "count check: " + "; ".join(diffs)


def setup_load(data_dir: str, bench) -> Store:  # bench: bench_contract.Bench
    """Untimed setup load (README 10) with the GC policy of setup loads (Design Notes "GC policy": off during the
    load, then ``gc.collect()``, ``gc.freeze()``, ``gc.enable()``), then the entity-count check (REQ-009); a mismatch
    raises ``CheckFailed`` (``failed`` record, exit 3). Used by M3, M5 and M6.
    """
    import gc

    from bench_contract import CheckFailed

    gc.disable()
    loaded = load(data_dir, bench.job.variant, bench.job.parallelism)
    loaded.shutdown()
    settle_gc()
    gc.enable()
    reason = check_counts(loaded.store, bench.job.dataset_dir)
    if reason is not None:
        raise CheckFailed(f"{reason} (setup load of {data_dir})")
    return loaded.store
