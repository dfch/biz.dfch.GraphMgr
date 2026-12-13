---
classification: null
created: '2026-12-13T11:26:47.641+01:00'
id: feat-1-spike-cs
status: planning
type: feat
updated: '2026-12-13T12:56:16.700+01:00'
version: 1.0.0
---

# Feature: Perf Spike: C# / .NET 10 Storage Engine

## Plan

### Overview

This throwaway spike measures the revised GraphMgr storage design (sharded JSONL files, graph held in memory, shard rewrite per write, git commits at stable states made by the user) in C# / .NET 10. It runs the C# part of the measurement catalogue of FEAT feat-3-spike-base (issue #3): M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o, on the shared datasets, with the shared protocol, on the four host runs `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and writes the shared result format, so that FEAT feat-4-spike-cmp (issue #4) can compare it one to one with the Python spike FEAT feat-2-spike-py (issue #2).

It informs decisions D1 (language), D2 (in-memory model), D3 (shard width), D4 (change detection) and D5 (cold start, including the schema-validation library), as defined in FEAT feat-4-spike-cmp. D6 (git) is checked by FEAT feat-3-spike-base.

Everything shared (data specification, canonical encoding, measurement catalogue with exact definitions, protocol, cap and stop policy, launcher, host runs, result format and naming scheme, thresholds, datasets, start, write and sample lists, schemas, fixtures, reference visited counts, shared SQL, locked project skeleton, toolchains, memory watchdog, remote run) is defined and provided by FEAT feat-3-spike-base and `spike/perf/README.md`; this plan does not repeat it.

### Requirements

- REQ-001: The C# benchmark fills the locked project skeleton `spike/perf/dotnet/` of FEAT feat-3-spike-base with code (no package or project-setting changes without a pull request into `dev`; runtime settings such as the GC mode are chosen per process by environment variables), reads the shared datasets, lists, schemas, fixtures, expected counts and SQL, and runs every repetition through the remote run tool and the launcher of FEAT feat-3-spike-base, signalling "ready" when queries can be answered.
- REQ-002: A C# in-memory store loads all shards of a dataset into: entities by id, outgoing and incoming adjacency per node, ids by type, and entities per shard in file order. Loading runs single-threaded and in parallel; the parallel degree is all logical cores, except in the `nxt-w8` host run, where `DOTNET_PROCESSOR_COUNT=8` limits the degree of parallelism, the thread pool and the server-GC heap count, and `DOTNET_GCNoAffinitize=1` keeps the GC heaps unpinned. The effective settings are recorded in `params` of every result.
- REQ-003: M1 (load, cold and warm, parse and index time separately) and M2 (`VmRSS`, which equals `Process.WorkingSet64` on Linux, plus the managed heap, both read after a full blocking GC) are measured as defined in `spike/perf/README.md` for every size, ratio, shard width and host run, in the load variants of Design Notes, including the server-GC variant for both M1 and M2.
- REQ-004: M1b (schema validation) is measured as defined in `spike/perf/README.md` with JsonSchema.Net (2020-12 copy) and NJsonSchema (draft 7 copy), for every size, ratio, shard width and host run, in every load variant (in parallel per shard in `par` and `par-sgc`), under the cap and stop policy. Schema preparation time and, where separable, the conversion or re-parse cost (JsonSchema.Net to `JsonElement`/`JsonNode`, NJsonSchema to Newtonsoft `JToken`) are reported as their own metrics. Before any timing, each library must classify every line of the invalid-line fixtures exactly as expected; a library that fails this check gets a `failed` record with the reason "fixture check", and its timings are not counted.
- REQ-005: M3 (single write) is measured as defined in `spike/perf/README.md`, using the shared write list, on a per-run copy.
- REQ-006: M4 (change detection) is measured as defined in `spike/perf/README.md`: part (s), the stat sweep and the XXH3-64 hash (`System.IO.Hashing.XxHash3`) of one median shard, in variant `st`; part (h), the full hash sweep, in variant `par`.
- REQ-007: M5 (traversal) is measured as defined in `spike/perf/README.md` on the shared start lists.
- REQ-008: M6 (SQLite built from the loaded store) is measured as defined in `spike/perf/README.md` with Microsoft.Data.Sqlite, `:memory:` and file, using the shared SQL definitions in `spike/perf/sql/` unchanged; memory increase is the RSS delta; every result records `sqlite_version()`.
- REQ-009: Correctness: entity counts after load equal the generator's counts; serializing an unchanged shard reproduces it byte for byte under the canonical encoding of `spike/perf/README.md` (every shard of s10k and s100k, and the shared sample list of 64 shards per s1m and s12m dataset); for every start node, the visited counts of M5 and M6 equal `expected/visited.jsonl`. A failed check gets a `failed` record with the reason.
- REQ-010: Every benchmark process writes its `ok` records (the launcher writes `stopped`, `skipped` and `failed` records for processes it stops) to `spike/perf/results/csharp/<host-run>/*.jsonl`; `spike/perf/results/csharp/RESULTS.md` summarizes all measurements, gives the threshold verdicts T1 to T6 per host run, ratio, shard width, variant and library for s1m and s12m and for all three D2 models (hybrid values labelled as an approximation), reports T1 a second time including M1b per library, names a difference between the SQLite versions of the two languages as a known limitation, and lists findings and anomalies.
- REQ-011: M4b (reload one shard) and M4c (watcher latency, with `FileSystemWatcher`, `lib` = `fsw`) are measured as defined in `spike/perf/README.md`.
- REQ-012: M6d (SQLite-only model; C# parses the JSONL and inserts through the shared prepared statements) and M6w (SQLite write path) are measured as defined in `spike/perf/README.md`, `:memory:` and file.
- REQ-013: M6c (reopen a SQLite cache file and apply changed shards) is measured as defined in `spike/perf/README.md`, with the shared SQL definitions.
- REQ-014: M6c-o (load the object store from an existing SQLite cache file and apply changed shards) is measured as defined in `spike/perf/README.md`, with the shared SQL definitions.

### Acceptance Criteria

- [ ] ACC-001: The benchmark builds and runs on all three hosts through the launcher and watchdog with identical SDK and package versions (checked against `results/env/<host>.json`), and the C# process starts and runs normally under the watchdog in the smoke runs.
- [ ] ACC-002: M1, M2 and M1b results exist for all 4 sizes, 3 ratios, 2 shard widths, 4 host runs and all load variants (or a recorded stop, skip or failure with reason), with the repetitions of the protocol.
- [ ] ACC-003: Both validation libraries pass the invalid-line fixture check, or the `failed` record is written and their timings are excluded.
- [ ] ACC-004: M3, M4 (both parts), M4b and M4c results exist for s1m and s12m (M4b for all sizes), both shard widths, all ratios and host runs, in the variants of Design Notes (or a recorded stop, skip or failure with reason).
- [ ] ACC-005: M5 and M6 results exist for all sizes, ratios and host runs with 3-character shards; M6d, M6w, M6c and M6c-o results exist for all sizes, ratios, both shard widths and all host runs (or a recorded stop, skip or failure with reason).
- [ ] ACC-006: All correctness checks of REQ-009 pass; any failure is fixed or recorded as a finding before RESULTS.md is final.
- [ ] ACC-007: RESULTS.md contains a verdict for every applicable threshold, host run, ratio, shard width, variant, library and D2 model, and the owner has reviewed it.
- [ ] ACC-008: Every result record passes the result checker of FEAT feat-3-spike-base and carries the effective processor count, GC mode, concurrent GC and runtime settings in `params`.

### Scope

#### Included

- C# measurements M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o.
- Raw results and the C# results report.

#### Explicitly Out Of Scope

- Everything FEAT feat-3-spike-base provides (data, lists, expected counts, SQL, skeleton, toolchains, launcher, run infrastructure, M7).
- Schema-validation libraries that generate code at build time (for example Corvus.JsonSchema): they contradict REQ 7875b04d-3141-4c52-a613-78c4dcf952ed (new types without code deployment).
- Embeddings, REST, MCP, storage providers and attachments.
- Production code quality and reuse of spike code in the product.
- The comparison and the DECs (FEAT feat-4-spike-cmp).

### Dependencies

#### Depends On

- FEAT feat-3-spike-base, Task 140.120: the intermediate pull request merged into `dev` (README.md approved, skeletons, SQL, lists, expected counts, launcher and run infrastructure, datasets on all hosts).

#### Blocks

- FEAT feat-4-spike-cmp: needs RESULTS.md (Task 160.110).

### Design Notes

**Variants (`lang` = `csharp`; names follow the naming scheme in `spike/perf/README.md`):**

| Variant | Meaning | Measurements |
|---|---|---|
| `st` | single-threaded load, workstation GC | M1, M1b, M2, M3, M4 (s: stat sweep, single shard), M4b, M4c, M5 |
| `par` | parallel load, workstation GC | M1, M1b, M2, M4 (h: full hash sweep) |
| `par-sgc` | parallel load, server GC (`DOTNET_gcServer=1`) | M1, M1b, M2 |
| `sqlite-mem`, `sqlite-file` | SQLite `:memory:` / file | M6, M6d, M6w; M6c and M6c-o (file only) |

M1b libraries (`lib`): `jsonschema-net`, `njsonschema`; M4c library: `fsw`. Every variant gets its own verdicts; none is chosen as the representative of the language (FEAT feat-4-spike-cmp).

**Runtime settings (recorded in `params`):** release build; tiered compilation and TieredPGO at their defaults; no ReadyToRun; concurrent GC at its default; the GC mode chosen per process by `DOTNET_gcServer`; every repetition in a new process started by the launcher, so T1 includes runtime start and JIT.

**Implementation notes:** ids as `Guid`, written as lowercase `D` format; timestamps as `DateTimeOffset`, written exactly as `yyyy-MM-ddTHH:mm:ss.fffZ` (not the round-trip format, which writes 7 fraction digits and `+00:00`); optional keys left out, never written as `null`; type strings interned; `attrs` kept as raw UTF-8 JSON with one shared instance for empty `{}`. Parsing with `Utf8JsonReader`, writing with `Utf8JsonWriter` with an encoder that follows the canonical encoding of `spike/perf/README.md`. In parallel loading, parse time is the wall time of the parallel parse phase and index time the wall time of merging the per-shard results into the global indexes.

**Schema validation:** JsonSchema.Net works on `System.Text.Json`, so each entity, including its raw `attrs`, is parsed into a validation form first; NJsonSchema works on Newtonsoft.Json, so each line is parsed a second time. Both costs are part of M1b, because they are what using that library means, and are also reported separately where they can be separated.

**Layout:**

```
spike/perf/dotnet/            C# benchmark (skeleton from FEAT feat-3-spike-base)
spike/perf/results/csharp/    <host-run>/*.jsonl, RESULTS.md
```

**Risks:** NJsonSchema may not pass the fixture check on the draft 7 copy (then `failed` and excluded); the 30-minute cap may stop NJsonSchema at s12m (recorded as stopped, larger sizes skipped); the memory at s12m is unknown, and a run that exceeds the limit on a host is recorded as stopped, which is itself a finding for D1 and D2.

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; data-driven JSON Schemas (the reason for M1b and for excluding build-time code generation).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; revisited by D2 and D5.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; revisited by D4.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; revisited by D3.

### Task List

#### Phase 100: Preparation

- [ ] Task 100.100: Create branch `feat-1-spike-cs` from `dev` after the intermediate pull request of FEAT feat-3-spike-base (Task 140.120) is merged.
- [ ] Task 100.110: Fill the C# skeleton `spike/perf/dotnet/` with the bench command structure and the "ready" signal for the launcher.

#### Phase 110: In-Memory Store, Load and Memory (M1, M2)

- [ ] Task 110.100: Implement the JSONL parser and the in-memory store (REQ-002).
- [ ] Task 110.110: Implement the M1 load benchmark, cold and warm, in the variants `st`, `par` and `par-sgc` (REQ-003).
- [ ] Task 110.120: Implement the M2 memory measurement for all three variants (REQ-003).
- [ ] Task 110.130: Implement the result writer for `ok` records with `params` (REQ-010, ACC-008).
- [ ] Task 110.140: Implement the entity-count check after load (REQ-009).

#### Phase 120: Schema Validation (M1b)

- [ ] Task 120.100: Implement the fixture check and M1b for JsonSchema.Net and NJsonSchema in all load variants, with preparation and conversion metrics (REQ-004).

#### Phase 130: Writes and Change Detection (M3, M4)

- [ ] Task 130.100: Implement the canonical shard serializer and the byte-identity check (REQ-009).
- [ ] Task 130.110: Implement M3 (REQ-005).
- [ ] Task 130.120: Implement M4, both parts (REQ-006).

#### Phase 140: Traversal and SQLite (M5, M6)

- [ ] Task 140.100: Implement M5 over the start lists (REQ-007).
- [ ] Task 140.110: Implement M6 with the shared SQL definitions (REQ-008).
- [ ] Task 140.120: Implement the check of M5 and M6 against `expected/visited.jsonl` (REQ-009).

#### Phase 145: Change Reaction and SQLite Models (M4b, M4c, M6d, M6w, M6c, M6c-o)

- [ ] Task 145.100: Implement M4b and M4c (REQ-011).
- [ ] Task 145.110: Implement M6d and M6w (REQ-012).
- [ ] Task 145.120: Implement M6c (REQ-013).
- [ ] Task 145.130: Implement M6c-o (REQ-014).

#### Phase 150: Runs

- [ ] Task 150.100: Smoke run of all measurements at s10k on nxt through the remote run tool; fix issues.
- [ ] Task 150.110: Smoke run at s10k on jsys0 and jsys1 through the remote run tool (ACC-001).
- [ ] Task 150.120: Full runs of all variants on all four host runs, one benchmark per host at a time.

#### Phase 160: Report

- [ ] Task 160.100: Write `results/csharp/RESULTS.md` (REQ-010).
- [ ] Task 160.110: Owner review of RESULTS.md; open a pull request into `dev` and merge after approval.

## Progress

### Current Status

**As of 2026-12-13**: Plan revised after the second refinement review and the owner decisions S1 to S10; ready for owner review. Starts after the intermediate pull request of FEAT feat-3-spike-base is merged.

### Blockers

- [ ] Owner review of this plan.
- [ ] FEAT feat-3-spike-base Task 140.120 merged into `dev`.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 12:56:00.000+01:00 - Revised after second refinement review

Applied S1 to S10 and the mechanical findings: M4 part (s) added to `st` (T6 input); `nxt-w8` via `DOTNET_PROCESSOR_COUNT=8` and `DOTNET_GCNoAffinitize=1`; GC mode per process by environment variable; M2 read after the full GC; launcher of the base writes `stopped`, `skipped` and `failed` records; fixture failures as `failed`; result writer planned once; M4c with `FileSystemWatcher`; M6c-o; M6d parsing in C#; shared sample list; verdicts per shard width and D2 model; SQLite version difference as known limitation; full paths to `spike/perf/README.md`.

#### 2026-12-13 12:31:00.000+01:00 - Revised after refinement review

Applied R1 to R8 and the mechanical findings of the first refinement review.

#### 2026-12-13 12:01:00.000+01:00 - Revised after planning decisions

Shared parts moved to FEAT feat-3-spike-base. Added three ratios, four host runs, M1b, the memory limit and the shared SQL definitions.

#### 2026-12-13 11:26:47.641+01:00 - Created

Plan drafted from the 2026-12-13 design discussion, together with FEAT feat-2-spike-py. GitHub issue #1 created.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 12:56:00.000+01:00 - Watcher and SQLite as used in practice

Per owner decisions S1 and S2 (recorded in FEAT feat-3-spike-base), C# uses its built-in `FileSystemWatcher` for M4c and the SQLite bundled with Microsoft.Data.Sqlite; version differences to Python are recorded, not aligned.

#### 2026-12-13 12:31:00.000+01:00 - No dependency between the language spikes

Per owner decisions R2 and R3 (recorded in FEAT feat-3-spike-base), the shared SQL definitions, the reference visited counts and the locked project skeleton come from the base. This feature and FEAT feat-2-spike-py can run in parallel and are checked against the same neutral reference.

#### 2026-12-13 12:01:00.000+01:00 - Shared parts in their own feature

The owner decided that the shared parts get their own feature, FEAT feat-3-spike-base, so that both language spikes depend on one finished base and have the same shape.

#### 2026-12-13 11:26:47.641+01:00 - Separate features per language

One feature per language (this one for C#, FEAT feat-2-spike-py for Python) so that each can be planned, run and reviewed on its own.

### Related PRs / Commits

- [Issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1): tracking issue for this feature.
- [Issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3): the shared base this feature depends on.
- [Issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2), [Issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4): the Python spike and the comparison.

### More Information

The estimates that motivated the spike come from the 2026-12-13 design discussion; they are deliberately not repeated, so that the measured numbers are not anchored on them.
