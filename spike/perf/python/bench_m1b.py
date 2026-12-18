"""M1b (load with JSON Schema validation, cache warm) (FEAT feat-2-spike-py, REQ-004, REQ-009; spike/perf/README.md
6.1, 6.2, 10, 12.2).

Libraries (``lib``) and schema copies (README 6.1): ``jsonschema`` and ``jsonschema-rs`` validate against the draft
2020-12 copy, ``fastjsonschema`` against the draft 7 copy. Schema selection: a line of ``nodes/`` against
``node/<type>.json``, a line of ``edges/`` against ``edge/<type>.json``, ``<type>`` being the line's ``type`` value (an
unknown type is invalid). Preparation (``prepare``): read the 14 schema files and build one validator per schema:
``jsonschema``: ``validator_for`` (from ``$schema``), ``check_schema``, then the validator's ``is_valid``;
``fastjsonschema``: ``compile`` (raises ``JsonSchemaValueException`` for an invalid instance); ``jsonschema-rs``:
``validator_for`` and ``is_valid`` (it converts each dict to its native form inside the call, so ``convert_sum``, an
optional metric, cannot be separated and is not written).

Order of one job:

1. ``gc.disable()``; import the library and the parser (part of T1, outside ``load_phase``, like the parser in M1).
2. The parent prepares the schemas (timed: one summand of ``schema_prepare``) and runs the fixture check (README 6.2,
   untimed): every case of ``fixtures/invalid-lines.jsonl``, parsed with the variant's parser, validated against
   ``<kind>/<schema>``, must get the verdict ``expected``. A mismatch writes a ``failed`` record ``fixture check:
   <case>`` (the first mismatching case; all are printed to stderr) and exits 3 without ready signal and timings.
3. Load as M1 (``bench_store.load``), with the chunk task ``validate_task``: per shard, parse all lines, then validate
   the shard's entities, in the process or thread that parsed it. GC (Design Notes "GC policy", owner decision of
   2026-12-13): ``cpython-st``, ``cpython-ft-st`` and the ``cpython-pp`` workers disable GC before parsing a shard
   and enable it before validating it; the index phase runs with GC off. ``cpython-ft-tp``: GC is process-wide, so
   the main thread enables it around the thread-pool stage (parse and validate interleave in parallel) and disables
   it before the index phase; the threads do not toggle it. Schemas are prepared once per process or worker: the
   single-threaded variants reuse the parent's validators; every ``cpython-pp`` worker process and every
   ``cpython-ft-tp`` pool thread prepares its own on its first chunk (timed, inside ``load_phase``).
4. Ready after the index phase (load and validation complete).
5. Untimed: pool shutdown, ``gc.collect()``, ``gc.freeze()``, ``gc.enable()`` (the ``gc_policy`` of README 11).
6. Checks (REQ-009, README 9.4): every entity valid (the datasets are valid; an invalid entity is a benchmark failure),
   ``entities_validated`` equals the entities loaded, entity counts equal ``expected/counts.json``; a failure writes a
   ``failed`` record (metric ``run``) and exits 3 without timings.
7. Records: ``t1``, ``load_phase``, ``validate_sum`` (sum over shards of the validation time, summed over workers),
   ``schema_prepare`` (maximum over the parent's and every worker's preparation), ``entities_validated``.
"""

import gc
import os
import sys
import threading
import time

from bench_contract import Bench, ms
from bench_store import NODES, check_counts, load, loads_of, parse_shard, parser_of, settle_gc

M1B_VARIANTS = ("cpython-st", "cpython-pp", "cpython-ft-st", "cpython-ft-tp")
LIBS = ("jsonschema", "fastjsonschema", "jsonschema-rs")
# README 6.1: the schema copy per library.
DRAFT = {"jsonschema": "draft-2020-12", "fastjsonschema": "draft-07", "jsonschema-rs": "draft-2020-12"}
KINDS = ("node", "edge")
FIXTURES = os.path.join("fixtures", "invalid-lines.jsonl")
# Invalid entities named in the reason of a failed validation (the total is always given).
MAX_REPORTED = 3
# A line without a known ``type`` (no schema) or that is not an object: invalid.
LOOKUP_ERRORS = (KeyError, TypeError)

# The validators of the current thread (st: the parent's; cpython-pp: the worker process's main thread; cpython-ft-tp:
# each pool thread): ``checks`` kind -> {type: check}, ``raising`` and ``exc`` (see ``Validators``).
_local = threading.local()


class Validators:
    """The prepared validators of one process or thread: kind (``node``, ``edge``) -> {type: check}.

    ``raising`` is false if ``check(entity)`` returns the verdict (``is_valid``) and true if it raises ``exc`` for an
    invalid entity and returns otherwise (``fastjsonschema``).
    """

    __slots__ = ("checks", "exc", "raising")

    def __init__(self, checks: dict[str, dict], raising: bool, exc: type[BaseException] | None) -> None:
        self.checks = checks
        self.raising = raising
        self.exc = exc


def import_lib(lib: str):  # returns the library module
    """Import the validation library (README 9.1: imports count in T1, so only in the M1b code path)."""
    if lib == "jsonschema":
        import jsonschema
        import jsonschema.validators

        return jsonschema
    if lib == "fastjsonschema":
        import fastjsonschema

        return fastjsonschema
    if lib == "jsonschema-rs":
        import jsonschema_rs

        return jsonschema_rs
    raise ValueError(f"lib {lib!r} is not an M1b library of Python (README 12.3)")


def prepare(lib: str, dataset_dir: str) -> tuple[Validators, int]:
    """Read the library's schema copy and build one validator per schema (README 6.1); the validators and the time."""
    import json

    mod = import_lib(lib)
    t = time.monotonic_ns()
    checks: dict[str, dict] = {}
    for kind in KINDS:
        folder = os.path.join(dataset_dir, "schemas", DRAFT[lib], kind)
        per_type = checks[kind] = {}
        for name in sorted(os.listdir(folder)):
            if not name.endswith(".json"):
                continue
            with open(os.path.join(folder, name), "rb") as fh:
                schema = json.loads(fh.read())
            if lib == "jsonschema":
                cls = mod.validators.validator_for(schema)
                cls.check_schema(schema)
                per_type[name[:-5]] = cls(schema).is_valid
            elif lib == "fastjsonschema":
                per_type[name[:-5]] = mod.compile(schema)
            else:
                per_type[name[:-5]] = mod.validator_for(schema).is_valid
    elapsed = time.monotonic_ns() - t
    if lib == "fastjsonschema":
        return Validators(checks, True, mod.JsonSchemaValueException), elapsed
    return Validators(checks, False, None), elapsed


def is_valid(v: Validators, check, entity: object) -> bool:
    """The verdict of one check (fixture check)."""
    if not v.raising:
        return bool(check(entity))
    try:
        check(entity)
    except v.exc:
        return False
    return True


def validate_items(v: Validators, checks: dict, items: list) -> list[int]:
    """Validate the parsed entities of one shard against the schema of their ``type``; the indexes of invalid ones."""
    bad = []
    if v.raising:
        errors = (v.exc, *LOOKUP_ERRORS)
        for i, e in enumerate(items):
            try:
                checks[e["type"]](e)
            except errors:
                bad.append(i)
    else:
        for i, e in enumerate(items):
            try:
                ok = checks[e["type"]](e)
            except LOOKUP_ERRORS:
                ok = False
            if not ok:
                bad.append(i)
    return bad


def fixture_check(v: Validators, lib: str, dataset_dir: str, parser: str) -> str | None:
    """The fixture check of README 6.2 (untimed): None if every case gets its expected verdict, else the reason."""
    loads = loads_of(parser)
    with open(os.path.join(dataset_dir, FIXTURES), "rb") as fh:
        cases = [loads(line) for line in fh.read().splitlines() if line]
    wrong = []
    for c in cases:
        check = v.checks.get(c["kind"], {}).get(c["schema"])
        got = "invalid" if check is None else ("valid" if is_valid(v, check, c["entity"]) else "invalid")
        if got != c["expected"]:
            wrong.append(c["case"])
            print(
                f"bench: fixture check: {lib}: case {c['case']}: got {got}, expected {c['expected']}", file=sys.stderr
            )
    n_valid = sum(1 for c in cases if c["expected"] == "valid")
    print(
        f"bench: fixture check: {lib} ({DRAFT[lib]}): {len(cases) - len(wrong)} of {len(cases)} cases as expected "
        f"({n_valid} valid, {len(cases) - n_valid} invalid)",
        file=sys.stderr,
    )
    if not cases:
        return f"fixture check: no cases in {FIXTURES}"
    return f"fixture check: {wrong[0]}" if wrong else None


def init_worker(lib: str, parser: str) -> None:
    """Initializer of every ``cpython-pp`` pool process: GC off, library and parser imported (not in the timings)."""
    gc.disable()
    import_lib(lib)
    loads_of(parser)


def _validators(lib: str, dataset_dir: str) -> tuple[Validators, int | None]:
    """The current thread's validators, prepared on first use; the preparation time if prepared now, else None."""
    v = getattr(_local, "validators", None)
    if v is not None:
        return v, None
    v, prep_ns = prepare(lib, dataset_dir)
    _local.validators = v
    return v, prep_ns


def validate_task(task: tuple) -> tuple[int, list[tuple[str, list]], int, tuple]:
    """Parse and validate a chunk of shards (parent, pool process or pool thread; ``bench_store.load`` task contract).

    ``task`` is ``(index, data_dir, relpaths, parser, slots, lib, dataset_dir, toggle_gc)``. Per shard: parse, then
    validate; with ``toggle_gc`` GC is disabled before the parse and enabled for the validation. Returns ``(index,
    [(relpath, items)], parse_ns, (validate_ns, validated, n_invalid, [(relpath, line index)], prep_ns))``.
    """
    index, data_dir, relpaths, parser, _slots, lib, dataset_dir, toggle_gc = task
    v, prep_ns = _validators(lib, dataset_dir)
    node_checks, edge_checks = v.checks["node"], v.checks["edge"]
    out = []
    parse_ns = validate_ns = validated = n_invalid = 0
    invalid: list[tuple[str, int]] = []
    clock = time.monotonic_ns
    for rel in relpaths:
        if toggle_gc:
            gc.disable()
        t = clock()
        items = parse_shard(data_dir, rel, parser)
        parse_ns += clock() - t
        if toggle_gc:
            gc.enable()
        t = clock()
        bad = validate_items(v, node_checks if rel.startswith(NODES) else edge_checks, items)
        validate_ns += clock() - t
        if toggle_gc:
            gc.disable()
        validated += len(items)
        if bad:
            n_invalid += len(bad)
            invalid.extend((rel, i) for i in bad[: MAX_REPORTED - len(invalid)])
        out.append((rel, items))
    return index, out, parse_ns, (validate_ns, validated, n_invalid, invalid, prep_ns)


def run(bench: Bench) -> int:
    """One M1b job (README 10)."""
    job = bench.job
    if job.variant not in M1B_VARIANTS:
        bench.write(bench.failed(f"M1b is not measured in variant {job.variant} (README 13)"))
        return 3
    if job.lib not in LIBS:
        bench.write(bench.failed(f"M1b lib {job.lib!r} is not one of {', '.join(LIBS)} (README 12.3)"))
        return 3
    lib, variant = job.lib, job.variant
    parser = parser_of(variant)

    gc.disable()
    import_lib(lib)
    loads_of(parser)
    v, parent_prep_ns = prepare(lib, job.dataset_dir)
    reason = fixture_check(v, lib, job.dataset_dir, parser)
    if reason is not None:
        print(f"bench: {reason}", file=sys.stderr)
        bench.write(bench.failed(reason))
        return 3
    _local.validators = v  # the single-threaded variants validate with the parent's validators

    pool_threads = variant == "cpython-ft-tp"
    loaded = load(
        job.data_dir,
        variant,
        job.parallelism,
        task=validate_task,
        task_extra=(lib, job.dataset_dir, not pool_threads),
        initializer=init_worker,
        initargs=(lib, parser),
        pool_gc=pool_threads,
    )
    t_ready = bench.ready()

    loaded.shutdown()
    settle_gc()
    gc.enable()

    store = loaded.store
    validate_ns = sum(x[0] for x in loaded.extras)
    validated = sum(x[1] for x in loaded.extras)
    n_invalid = sum(x[2] for x in loaded.extras)
    preps = [parent_prep_ns] + [x[4] for x in loaded.extras if x[4] is not None]
    reason = None
    if n_invalid:
        first = [p for x in loaded.extras for p in x[3]][:MAX_REPORTED]
        named = ", ".join(f"{rel} line {i + 1} (type {store.shards[rel][i].get('type')!r})" for rel, i in first)
        reason = f"validation: {n_invalid} of {validated} entities invalid with {lib}; first: {named}"
    elif validated != len(store.entities):
        reason = f"validation: entities_validated {validated} != entities {len(store.entities)}"
    else:
        reason = check_counts(store, job.dataset_dir)
    if reason is not None:
        print(f"bench: {reason}", file=sys.stderr)
        bench.write(bench.failed(reason))
        return 3

    bench.write(
        bench.record("t1", bench.t1_ms(), "ms"),
        bench.record("load_phase", ms(t_ready - loaded.t_start_ns), "ms"),
        bench.record("validate_sum", ms(validate_ns), "ms"),
        bench.record("schema_prepare", ms(max(preps)), "ms"),
        bench.record("entities_validated", validated, "count"),
    )
    print(
        f"bench: M1b {variant} {lib}: validated {validated}, schema preparations {len(preps)} "
        f"(max {ms(max(preps))} ms), validate_sum {ms(validate_ns)} ms",
        file=sys.stderr,
    )
    return 0
