---
classification: null
created: '2026-12-13T11:27:27.517+01:00'
id: feat-2-spike-py
status: planning
type: feat
updated: '2026-12-13T12:57:19.165+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Python 3.14 Storage Engine

## Plan

### Overview

This throwaway spike measures the revised GraphMgr storage design (sharded JSONL files, graph held in memory, shard rewrite per write, git commits at stable states made by the user) in Python 3.14. It runs the Python part of the measurement catalogue of FEAT feat-3-spike-base (issue #3): M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o, on the shared datasets, with the shared protocol, on the four host runs `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and writes the shared result format, so that FEAT feat-4-spike-cmp (issue #4) can compare it one to one with the C# spike FEAT feat-1-spike-cs (issue #1).

Python matters because SpecMgr and the current repository scaffold use it. Its main unknowns at 1M+ entities are memory per entity (dict-based objects) and parallel loading (GIL; process pool with pickling cost; the free-threaded build and its single-thread cost). It informs decisions D1 (language), D2 (in-memory model), D3 (shard width, where the language matters), D4 (change detection) and D5 (cold start, including the schema-validation library), as defined in FEAT feat-4-spike-cmp.

Everything shared (data specification, canonical encoding, measurement catalogue with exact definitions, protocol, cap and stop policy, launcher, host runs, result format and naming scheme, thresholds, datasets, start, write and sample lists, schemas, fixtures, reference visited counts, shared SQL, locked project skeleton with the 3.14t handling, toolchains, memory watchdog, remote run) is defined and provided by FEAT feat-3-spike-base and `spike/perf/README.md`; this plan does not repeat it.

### Requirements

- REQ-001: The Python benchmark fills the locked uv project skeleton `spike/perf/python/` of FEAT feat-3-spike-base with code (no package changes without a pull request into `dev`), reads the shared datasets, lists, schemas, fixtures, expected counts and SQL, and runs every repetition through the remote run tool and the launcher of FEAT feat-3-spike-base, signalling "ready" when queries can be answered.
- REQ-002: A Python in-memory store loads all shards into: entities by id (the parsed dicts), outgoing and incoming adjacency per node, ids by type, and entities per shard in file order. Loading runs in the variants of Design Notes; the parallel degree is all logical cores, except in the `nxt-w8` host run, where it is 8. The effective settings are recorded in `params` of every result.
- REQ-003: M1 (load, cold and warm) and M2 are measured as defined in `spike/perf/README.md`, per load variant, for every size, ratio, shard width and host run:
  - parse and index time are the wall times of the parse phase and of the index phase, in every variant;
  - in `cpython-pp` the pool uses the `forkserver` start method (set explicitly) and its start-up is inside the timed region; the parse phase is the wall time from submitting the shards until the parent has received all parsed shards (worker parsing, pickling and parent unpickling), the summed worker-side parse time is reported separately, and the index phase is the parent's merge;
  - M2 is `VmRSS` read after `gc.collect()` and `gc.freeze()`; for `cpython-pp` it is the PSS peak of the whole process tree during load, recorded by the watchdog (T2 is judged on it), plus the parent's resident memory after the pool has shut down, for information.
- REQ-004: M1b (schema validation) is measured as defined in `spike/perf/README.md` with `jsonschema` (2020-12 copy), `fastjsonschema` (draft 7 copy) and `jsonschema-rs` (2020-12 copy), for every size, ratio, shard width and host run, in every load variant where the library installs (in parallel per shard in the workers or threads of `cpython-pp` and `cpython-ft-tp`), under the cap and stop policy. Schema preparation time (including `fastjsonschema` compile time) and, for `jsonschema-rs`, the conversion cost where separable, are reported as their own metrics. Before any timing, each library must classify every line of the invalid-line fixtures exactly as expected; a library that fails this check gets a `failed` record with the reason "fixture check", and its timings are not counted.
- REQ-005: M3 (single write) is measured as defined in `spike/perf/README.md`, using the shared write list, on a per-run copy.
- REQ-006: M4 (change detection) is measured as defined in `spike/perf/README.md`: part (s), the stat sweep with `os.stat` on the known shard file list and the `xxh3_64` hash of one median shard, in `cpython-st`; part (h), the full hash sweep, in `cpython-pp` and `cpython-ft-tp`.
- REQ-007: M5 (traversal) is measured as defined in `spike/perf/README.md` on the shared start lists.
- REQ-008: M6 (SQLite built from the loaded store) is measured as defined in `spike/perf/README.md` with `sqlite3`, `:memory:` and file, using the shared SQL definitions in `spike/perf/sql/` unchanged; memory increase is the RSS delta; every result records `sqlite_version()`.
- REQ-009: Correctness: entity counts after load equal the generator's counts; serializing an unchanged shard reproduces it byte for byte under the canonical encoding of `spike/perf/README.md`, for every serializer M3 uses (orjson, and the stdlib `json` serializer with compact separators where orjson is excluded for 3.14t), on every shard of s10k and s100k and on the shared sample list of 64 shards per s1m and s12m dataset; for every start node, the visited counts of M5 and M6 equal `expected/visited.jsonl`. A failed check gets a `failed` record with the reason.
- REQ-010: Every benchmark process writes its `ok` records (the launcher writes `stopped`, `skipped` and `failed` records for processes it stops) to `spike/perf/results/python/<host-run>/*.jsonl`; `spike/perf/results/python/RESULTS.md` summarizes all measurements, gives the threshold verdicts T1 to T6 per host run, ratio, shard width, variant and library for s1m and s12m and for all three D2 models (hybrid values labelled as an approximation), reports T1 a second time including M1b per library, names a difference between the SQLite versions of the two languages as a known limitation, and lists findings and anomalies.
- REQ-011: M4b (reload one shard) and M4c (watcher latency) are measured as defined in `spike/perf/README.md`; M4c runs with both `watchdog` and `inotify_simple` (`lib` = `watchdog`, `inotify-simple`).
- REQ-012: M6d (SQLite-only model; Python parses the JSONL and inserts through the shared prepared statements) and M6w (SQLite write path) are measured as defined in `spike/perf/README.md`, `:memory:` and file.
- REQ-013: M6c (reopen a SQLite cache file and apply changed shards) is measured as defined in `spike/perf/README.md`, with the shared SQL definitions.
- REQ-014: An extra memory run, variant `cpython-st-slots`, with `__slots__` classes and ids as `int` (UUID as 128-bit integer) measures M1 and M2 at s1m and s12m, ratio 1:5, 3-character shards, on all host runs; it is reported as information and does not replace the main variants.
- REQ-015: M6c-o (load the object store from an existing SQLite cache file and apply changed shards) is measured as defined in `spike/perf/README.md`, with the shared SQL definitions.
- REQ-016: If the free-threaded variants use the stdlib `json` parser (orjson excluded for 3.14t), the conditional variant `cpython-st-json` measures M1 and M2 with stdlib `json` on the GIL build, for the same sizes, ratios, shard widths and host runs as `cpython-st`, to separate the parser effect from the free-threading effect. If orjson is available for 3.14t, the variant is recorded as not needed.

### Acceptance Criteria

- [ ] ACC-001: The benchmark runs on all three hosts through the launcher and watchdog with identical interpreter and package versions (checked against `results/env/<host>.json`).
- [ ] ACC-002: M1, M2 and M1b results exist for all load variants, 4 sizes, 3 ratios, 2 shard widths and 4 host runs (or a recorded stop, skip or failure with reason, or a variant or library excluded for 3.14t as listed by FEAT feat-3-spike-base), with the repetitions of the protocol; `cpython-st-json` results exist, or the variant is recorded as not needed (REQ-016).
- [ ] ACC-003: All three validation libraries pass the invalid-line fixture check, or the `failed` record is written and their timings are excluded.
- [ ] ACC-004: M3, M4 (both parts), M4b and M4c results exist for s1m and s12m (M4b for all sizes), both shard widths, all ratios and host runs, in the variants of Design Notes (or a recorded stop, skip or failure with reason).
- [ ] ACC-005: M5 and M6 results exist for all sizes, ratios and host runs with 3-character shards; M6d, M6w, M6c and M6c-o results exist for all sizes, ratios, both shard widths and all host runs (or a recorded stop, skip or failure with reason).
- [ ] ACC-006: All correctness checks of REQ-009 pass; any failure is fixed or recorded as a finding before RESULTS.md is final.
- [ ] ACC-007: RESULTS.md contains a verdict for every applicable threshold, host run, ratio, shard width, variant, library and D2 model, and the owner has reviewed it.
- [ ] ACC-008: Every result record passes the result checker of FEAT feat-3-spike-base and carries the effective parallelism, GC policy, parser and start method in `params`.
- [ ] ACC-009: The extra `cpython-st-slots` run of REQ-014 exists for all its configurations (or a recorded stop with reason).

### Scope

#### Included

- Python measurements M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o in the variants of Design Notes, the extra `cpython-st-slots` run and the conditional `cpython-st-json` run.
- Raw results and the Python results report.

#### Explicitly Out Of Scope

- Everything FEAT feat-3-spike-base provides (data, lists, expected counts, SQL, skeleton, toolchains, launcher, run infrastructure, M7).
- PyPy, Cython, Rust extensions written for the spike, and other non-standard runtimes (`jsonschema-rs` is used as an ordinary package).
- Embeddings, REST, MCP, storage providers and attachments.
- Production code quality and reuse of spike code in the product.
- The comparison and the DECs (FEAT feat-4-spike-cmp).

### Dependencies

#### Depends On

- FEAT feat-3-spike-base, Task 140.120: the intermediate pull request merged into `dev` (README.md approved, skeletons, SQL, lists, expected counts, launcher and run infrastructure, datasets on all hosts).

#### Blocks

- FEAT feat-4-spike-cmp: needs RESULTS.md (Task 160.110).

### Design Notes

**Variants (`lang` = `python`; names follow the naming scheme in `spike/perf/README.md`):**

| Variant | Interpreter | Mode | Measurements |
|---|---|---|---|
| `cpython-st` | CPython 3.14 (GIL), orjson | single-threaded | M1, M1b, M2, M3, M4 (s: stat sweep, single shard), M4b, M4c, M5 |
| `cpython-pp` | CPython 3.14 (GIL), orjson | process pool | M1, M1b, M2, M4 (h: full hash sweep) |
| `cpython-ft-st` | CPython 3.14t (free-threaded) | single-threaded | M1, M1b, M2, M3, M4b, M5 |
| `cpython-ft-tp` | CPython 3.14t (free-threaded) | thread pool | M1, M1b, M2, M4 (h: full hash sweep) |
| `cpython-st-slots` | CPython 3.14 (GIL) | single-threaded, `__slots__` and int ids | M1, M2 (extra run, REQ-014) |
| `cpython-st-json` | CPython 3.14 (GIL), stdlib `json` | single-threaded | M1, M2 (conditional, REQ-016) |
| `sqlite-mem`, `sqlite-file` | CPython 3.14, `sqlite3` | | M6, M6d, M6w; M6c and M6c-o (file only) |

The parser (orjson, or stdlib `json` where orjson is excluded for 3.14t) is recorded in `params`. M1b libraries (`lib`): `jsonschema`, `fastjsonschema`, `jsonschema-rs`; M4c libraries: `watchdog`, `inotify-simple`. Every variant gets its own verdicts; none is chosen as the representative of the language (FEAT feat-4-spike-cmp). If a compiled package is excluded for 3.14t (for example orjson, xxhash, jsonschema-rs, or `rpds-py` under `jsonschema`), the affected measurement of the free-threaded variant uses the listed fallback (stdlib `json`) or is recorded as `skipped` with the exclusion as reason.

**GC policy (identical in all variants, recorded in `params`):** `gc.disable()` during load; after the ready signal, `gc.collect()` and `gc.freeze()` run outside the M1 timed region and their time is reported as its own metric (`post_load_gc`); M2 is read after them; GC is enabled during all other measurements. Every repetition runs in a new process started by the launcher, so T1 includes interpreter start and imports.

**Implementation notes:** entities are kept as the dicts that orjson returns (the idiomatic Python form); ids and timestamps stay strings; adjacency as `dict[str, list[str]]`. Serialization with `orjson.dumps` in the key order of the parsed dict; the canonical encoding of `spike/perf/README.md` was chosen so that orjson's compact output matches it. The new `updated` value in M3 comes from the shared write list.

**Schema validation:** `jsonschema` validates the parsed dicts directly; `fastjsonschema` compiles each schema once per process or worker (compile time reported separately); `jsonschema-rs` converts each dict to its native form, and that cost is part of M1b and reported separately where it can be separated.

**Layout:**

```
spike/perf/python/            uv project (skeleton from FEAT feat-3-spike-base)
spike/perf/results/python/    <host-run>/*.jsonl, RESULTS.md
```

**Risks:**

- Memory at s12m may hit the limit on a host (recorded as stopped, larger sizes skipped; itself a finding for D1 and D2).
- Compiled packages may have no wheel for 3.14t (handled by the skeleton and the fallback rule above; `cpython-st-json` keeps the comparison fair).
- `jsonschema` will probably hit the 30-minute cap at s12m (recorded as stopped).
- The free-threaded build is slower single-threaded than the GIL build (measured by `cpython-ft-st`, not avoided).
- Pickling large dicts with the `forkserver` start method may dominate the process-pool load (measured, not avoided).
- orjson's output may differ from the canonical encoding in an unforeseen detail (found by the byte-identity check; fallback: a small custom serializer, recorded).

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; data-driven JSON Schemas (the reason for M1b).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; revisited by D2 and D5.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; revisited by D4.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; revisited by D3.

### Task List

#### Phase 100: Preparation

- [ ] Task 100.100: Create branch `feat-2-spike-py` from `dev` after the intermediate pull request of FEAT feat-3-spike-base (Task 140.120) is merged.
- [ ] Task 100.110: Fill the uv skeleton `spike/perf/python/` with the bench command structure and the "ready" signal for the launcher.

#### Phase 110: In-Memory Store, Load and Memory (M1, M2)

- [ ] Task 110.100: Implement the JSONL loader and the in-memory store (REQ-002).
- [ ] Task 110.110: Implement the M1 load benchmark for all load variants, cold and warm, with the phase timings and the GC policy (REQ-003).
- [ ] Task 110.120: Implement the M2 memory measurement, including the process-pool definition, and the extra `cpython-st-slots` run (REQ-003, REQ-014).
- [ ] Task 110.130: Implement the result writer for `ok` records with `params` (REQ-010, ACC-008).
- [ ] Task 110.140: Implement the entity-count check after load (REQ-009).
- [ ] Task 110.150: Decide from the skeleton's 3.14t parser outcome whether `cpython-st-json` is needed; implement and run it, or record it as not needed (REQ-016).

#### Phase 120: Schema Validation (M1b)

- [ ] Task 120.100: Implement the fixture check and M1b for `jsonschema`, `fastjsonschema` and `jsonschema-rs` in all load variants, with preparation and conversion metrics (REQ-004).

#### Phase 130: Writes and Change Detection (M3, M4)

- [ ] Task 130.100: Implement the shard serializers and the byte-identity check for every serializer M3 uses (REQ-009).
- [ ] Task 130.110: Implement M3 (REQ-005).
- [ ] Task 130.120: Implement M4, both parts (REQ-006).

#### Phase 140: Traversal and SQLite (M5, M6)

- [ ] Task 140.100: Implement M5 over the start lists (REQ-007).
- [ ] Task 140.110: Implement M6 with the shared SQL definitions (REQ-008).
- [ ] Task 140.120: Implement the check of M5 and M6 against `expected/visited.jsonl` (REQ-009).

#### Phase 145: Change Reaction and SQLite Models (M4b, M4c, M6d, M6w, M6c, M6c-o)

- [ ] Task 145.100: Implement M4b, and M4c with both watcher libraries (REQ-011).
- [ ] Task 145.110: Implement M6d and M6w (REQ-012).
- [ ] Task 145.120: Implement M6c (REQ-013).
- [ ] Task 145.130: Implement M6c-o (REQ-015).

#### Phase 150: Runs

- [ ] Task 150.100: Smoke run of all measurements at s10k on nxt through the remote run tool; fix issues.
- [ ] Task 150.110: Smoke run at s10k on jsys0 and jsys1 through the remote run tool (ACC-001).
- [ ] Task 150.120: Full runs of all variants on all four host runs, one benchmark per host at a time.

#### Phase 160: Report

- [ ] Task 160.100: Write `results/python/RESULTS.md` (REQ-010).
- [ ] Task 160.110: Owner review of RESULTS.md; open a pull request into `dev` and merge after approval.

## Progress

### Current Status

**As of 2026-12-13**: Plan revised after the second refinement review and the owner decisions S1 to S10; ready for owner review. Starts after the intermediate pull request of FEAT feat-3-spike-base is merged; it does not depend on FEAT feat-1-spike-cs.

### Blockers

- [ ] Owner review of this plan.
- [ ] FEAT feat-3-spike-base Task 140.120 merged into `dev`.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 12:57:00.000+01:00 - Revised after second refinement review

Applied S1 to S10 and the mechanical findings: M4c with `watchdog` and `inotify_simple`; byte identity for every serializer M3 uses; variant names `cpython-st-slots` and conditional `cpython-st-json` with task and acceptance criterion; GC collection and freeze outside the M1 timing, reported separately; T2 for the process pool on the PSS peak; phase timings for every variant and an exact process-pool definition; fallback rule for all compiled packages on 3.14t; M4 parts named explicitly; M1b in parallel per shard in the parallel variants; M6c-o; M6d parsing in Python; launcher of the base writes `stopped`, `skipped` and `failed` records; verdicts per shard width and D2 model; full paths to `spike/perf/README.md`.

#### 2026-12-13 12:32:00.000+01:00 - Revised after refinement review

Applied R1 to R8 and the mechanical findings of the first refinement review.

#### 2026-12-13 12:02:00.000+01:00 - Revised after planning decisions

Data, generator and git benchmark now come from FEAT feat-3-spike-base. Added three ratios, four host runs, M1b, the memory limit and watchdog.

#### 2026-12-13 11:28:00.000+01:00 - Created

Plan drafted from the 2026-12-13 design discussion, together with FEAT feat-1-spike-cs. GitHub issue #2 created.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 12:57:00.000+01:00 - Watcher libraries, own SQLite and PSS memory

Per owner decisions S1, S2 and S8 (recorded in FEAT feat-3-spike-base): M4c runs with `watchdog` (the realistic production choice) and `inotify_simple` (the raw backend, comparable to C#); Python uses the SQLite of its own `sqlite3` binding; the process pool is judged on the PSS peak of its process tree, so shared pages are not counted twice.

#### 2026-12-13 12:32:00.000+01:00 - Independent of the C# spike

Per owner decisions R2 and R3 (recorded in FEAT feat-3-spike-base), the shared SQL definitions, the reference visited counts and the locked project skeleton come from the base, so this feature runs in parallel with FEAT feat-1-spike-cs and is checked against the same neutral reference.

#### 2026-12-13 12:02:00.000+01:00 - Shared base instead of C# dependency

The datasets, start lists, schemas and fixtures come from FEAT feat-3-spike-base, so both languages measure identical bytes and the same start nodes.

### Related PRs / Commits

- [Issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2): tracking issue for this feature.
- [Issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3): the shared base this feature depends on.
- [Issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1), [Issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4): the C# spike and the comparison.

### More Information

The estimates that motivated the spike come from the 2026-12-13 design discussion; they are deliberately not repeated, so that the measured numbers are not anchored on them.
