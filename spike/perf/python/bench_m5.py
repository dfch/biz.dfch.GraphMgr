"""M5 (traversal in memory) and the query protocol shared with M6 (FEAT feat-2-spike-py, REQ-007, REQ-009;
spike/perf/README.md 6.3, 6.6, 9.4, 10, 12.2).

Variants (README 13): ``cpython-st`` (orjson) and ``cpython-ft-st`` (stdlib ``json``), width 3 only; the setup load
uses the single-threaded procedure of the variant (``bench_store.setup_load``).

Order of one job:

1. Start lists (``start/<query>.txt``) and ``expected/visited.jsonl`` are read (untimed).
2. Setup load of ``data_dir`` (untimed; GC off during the load, then ``gc.collect()``, ``gc.freeze()``,
   ``gc.enable()``), entity-count check.
3. Ready signal (after the setup load, before the measured operations; no ``t1``, README 12.2).
4. Per query in the order ``neighbours``, ``hop2``, ``hop3`` (``run_queries``): one untimed pass over the query's
   start list, then one timed pass; each operation is timed on its own (GC on). A query returns the distinct visited
   node ids, start excluded; visited = their number.
5. Check (REQ-009, README 9.4), untimed, after all timed passes: for every start node, the visited count of the timed
   pass equals ``expected/visited.jsonl``; a mismatch writes one ``failed`` record (metric ``run``, no timings) and
   exits 3.
6. Records per ``query``: ``query_p50``, ``query_p95``, ``query_p99``, ``query_count`` and ``visited_sum`` (sum of
   the visited counts of the timed pass).

Queries (README 10, M5): ``neighbours``: distance 1 over all edge types, both directions; ``hop2``, ``hop3``: distance
1 to 2 or 1 to 3 over ``from``, ``to`` and ``cc`` edges only, ignoring direction (breadth-first, level by level, over
the store's ``out`` and ``inc`` adjacency, whose values are ``(edge type, neighbour id)``).
"""

import os
import time

from bench_contract import Bench, CheckFailed

QUERIES = ("neighbours", "hop2", "hop3")
HOP_TYPES = frozenset(("from", "to", "cc"))  # README 10: hop2 and hop3 follow only these edge types
DEPTH = {"hop2": 2, "hop3": 3}
M5_VARIANTS = ("cpython-st", "cpython-ft-st")


def start_lists(dataset_dir: str) -> dict[str, list[str]]:
    """The start list of every query (README 6.3), one id per line."""
    lists = {}
    for q in QUERIES:
        with open(os.path.join(dataset_dir, "start", f"{q}.txt"), "rb") as fh:
            lists[q] = fh.read().decode("ascii").split()
    return lists


def expected_visited(dataset_dir: str) -> dict[tuple[str, str], int]:
    """``expected/visited.jsonl`` (README 6.6) as ``(query, start id) -> visited``."""
    import json

    with open(os.path.join(dataset_dir, "expected", "visited.jsonl"), "rb") as fh:
        rows = [json.loads(line) for line in fh.read().splitlines()]
    return {(r["query"], r["start_id"]): r["visited"] for r in rows}


def run_queries(lists: dict[str, list[str]], query_of) -> dict[str, tuple[list[int], list[int]]]:
    """The M5 protocol (README 10), shared by M6: per query one untimed pass over the start list, then one timed
    pass, each operation timed on its own. ``query_of(query)`` returns a function ``start id -> sized collection of
    the visited node ids``; its ``len`` is taken after the clock stops. Returns per query ``(durations_ns, visited)``
    of the timed pass, in start-list order.
    """
    clock = time.monotonic_ns
    results = {}
    for q in QUERIES:
        starts = lists[q]
        fn = query_of(q)
        for s in starts:  # untimed pass
            fn(s)
        durations, visited = [], []
        for s in starts:
            t = clock()
            r = fn(s)
            durations.append(clock() - t)
            visited.append(len(r))
        results[q] = (durations, visited)
    return results


def check_visited(
    lists: dict[str, list[str]], results: dict[str, tuple[list[int], list[int]]], expected: dict, label: str
) -> None:
    """REQ-009, README 9.4: every visited count of the timed pass equals ``expected/visited.jsonl``; raises
    ``CheckFailed`` with the first mismatch (all mismatches counted)."""
    bad = []
    for q in QUERIES:
        for s, v in zip(lists[q], results[q][1], strict=True):
            want = expected.get((q, s))
            if want != v:
                bad.append(f"{q} {s}: {v} visited, expected {want}")
    if bad:
        raise CheckFailed(f"visited check ({label}): {len(bad)} mismatches; first: {bad[0]}")


def query_records(bench: Bench, results: dict[str, tuple[list[int], list[int]]]) -> list[dict[str, object]]:
    """Per query: ``query_*`` latency and ``visited_sum`` (README 12.2)."""
    records = []
    for q in QUERIES:
        durations, visited = results[q]
        records += bench.latency("query", durations, query=q)
        records.append(bench.record("visited_sum", sum(visited), "count", query=q))
    return records


def traversals(store):  # returns query name -> function(start id) -> set of visited node ids
    """The in-memory queries of README 10 (M5) over the store's adjacency."""
    out, inc = store.out, store.inc
    empty: dict = {}

    def neighbours(start: str) -> set:
        visited = {m for _, m in out.get(start, empty).values()}
        visited.update(m for _, m in inc.get(start, empty).values())
        visited.discard(start)
        return visited

    def hops(depth: int):
        types = HOP_TYPES

        def hop(start: str) -> set:
            visited = {start}
            frontier = [start]
            for _ in range(depth):
                nxt = []
                for n in frontier:
                    for adj in (out.get(n), inc.get(n)):
                        if adj:
                            for t, m in adj.values():
                                if t in types and m not in visited:
                                    visited.add(m)
                                    nxt.append(m)
                frontier = nxt
            visited.discard(start)
            return visited

        return hop

    fns = {"neighbours": neighbours, "hop2": hops(DEPTH["hop2"]), "hop3": hops(DEPTH["hop3"])}
    return fns.__getitem__


def run(bench: Bench) -> int:
    """One M5 job."""
    from bench_store import setup_load

    job = bench.job
    if job.variant not in M5_VARIANTS:
        bench.write(bench.failed(f"M5 is not measured in variant {job.variant} (README 13)"))
        return 3
    lists = start_lists(job.dataset_dir)
    expected = expected_visited(job.dataset_dir)

    store = setup_load(job.data_dir, bench)
    bench.ready()

    results = run_queries(lists, traversals(store))
    check_visited(lists, results, expected, "M5 in memory")
    bench.write(*query_records(bench, results))
    return 0
