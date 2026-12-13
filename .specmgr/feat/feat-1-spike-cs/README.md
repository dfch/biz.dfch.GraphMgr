---
classification: null
created: '2026-12-13T11:26:47.641+01:00'
id: feat-1-spike-cs
status: planning
type: feat
updated: '2026-12-13T22:55:44.419+01:00'
version: 1.0.0
---

# Feature: Perf Spike: C# / .NET 10 Storage Engine

## Plan

### Overview

This throwaway spike measures the revised GraphMgr storage design (sharded JSONL files, graph held in memory, shard rewrite per write, git commits at stable states made by the user) in C# / .NET 10. It runs the C# part of the measurement catalogue of FEAT feat-3-spike-base (issue #3): M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o, on the shared datasets, with the shared protocol, on the four host runs `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and writes the shared result format, so that FEAT feat-4-spike-cmp (issue #4) can compare it one to one with the Python spike FEAT feat-2-spike-py (issue #2).

It informs decisions D1 (language), D2 (in-memory model), D3 (shard width), D4 (change detection) and D5 (cold start, including the schema-validation library), as defined in FEAT feat-4-spike-cmp. D6 (git) is checked by FEAT feat-3-spike-base.

Everything shared (data specification, canonical encoding, measurement catalogue with exact definitions, protocol, cap and stop policy, launcher, host runs, result format and naming scheme, thresholds, datasets, start, write and sample lists, schemas, fixtures, reference visited counts, shared SQL, locked project skeleton, toolchains, memory watchdog, remote run) is defined and provided by FEAT feat-3-spike-base and `spike/perf/README.md` (RM below); this plan does not repeat it. The joint run schedule of both language spikes is TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0.

### Requirements

- REQ-001: The C# benchmark fills the locked project skeleton `spike/perf/dotnet/` of FEAT feat-3-spike-base with code, reads the shared datasets, lists, schemas, fixtures, expected counts and SQL, and runs every repetition through the remote run tool and the launcher of FEAT feat-3-spike-base, signalling "ready" when queries can be answered. Runtime settings such as the GC mode are chosen per process by environment variables. Change rule (RM section 16): the intermediate pull request of FEAT feat-3-spike-base is merged, so RM, the naming scheme (RM 12.3), the metric vocabulary (RM 12.2), the expected-record matrix (RM 13), `results/schema.json` and the shared files RM defines (datasets, lists, `sql/`, the launcher contract), as well as the packages and project settings of the locked skeleton, change only by a pull request into `dev` with owner approval; a spike that needs such a change opens that pull request and does not work around RM.
- REQ-002: A C# in-memory store loads all shards of a dataset into: entities by id, outgoing and incoming adjacency per node, ids by type, and entities per shard in file order. Loading runs single-threaded and in parallel; every parallel step (parallel load, parallel validation, hash sweep) uses exactly `P` = `job.parallelism` workers (`MaxDegreeOfParallelism` = `P`), and `params.threads` = `P` in parallel variants (1 in single-threaded ones). In the `nxt-w8` host run, the launcher also sets `DOTNET_PROCESSOR_COUNT=8`, which limits the thread pool and the server-GC heap count, and `DOTNET_GCNoAffinitize=1`, which keeps the GC heaps unpinned. The effective settings are recorded in `params` of every result.
- REQ-003: M1 (load, cold and warm, parse and index time separately) and M2 are measured as defined in RM for every size, ratio, shard width and host run, in the load variants of Design Notes, including the server-GC variant. M2 has no configuration of its own: the warm M1 job writes the M2 records (`measurement` = `M2`, `params.cache` = `warm`) after ready, after `GC.Collect(2, GCCollectionMode.Forced, true, true)`, with the metrics `rss` (`VmRSS` from `/proc/self/status`) and `managed_heap` (`GC.GetGCMemoryInfo().HeapSizeBytes`).
- REQ-004: M1b (schema validation) is measured as defined in RM with JsonSchema.Net (2020-12 copy) and NJsonSchema (draft 7 copy), for every size, ratio, shard width and host run, in every load variant (in parallel per shard in `par` and `par-sgc`), with cache `warm` only, under the cap and stop policy. Schema preparation time and, where separable, the conversion or re-parse cost (JsonSchema.Net to `JsonElement`/`JsonNode`, NJsonSchema to Newtonsoft `JToken`) are reported as their own metrics. Before any timing, each library must classify every line of the invalid-line fixtures exactly as expected; a library that fails this check gets a `failed` record with the reason `fixture check: <case>` (RM 6.2), and its timings are not counted.
- REQ-005: M3 (single write) is measured as defined in RM, using the shared write lists: the benchmark applies `m3-nofsync.jsonl` on `data_dir`, releases the store, does a fresh untimed setup load from `<work_dir>/data-fsync/` (the second run copy, which the launcher creates; the benchmark creates no copies) and applies `m3-fsync.jsonl` there.
- REQ-006: M4 (change detection) is measured as defined in RM: part (s), the stat sweep and the XXH3-64 hash (`System.IO.Hashing.XxHash3`) of one median shard, in variant `st`, without a series; part (h), the full hash sweep, in variant `par`, with cache `cold` and `warm`. The stat sweep reads `st_size` and the exact `st_mtime_ns` through P/Invoke of `stat` (not `File.GetLastWriteTimeUtc`, which has 100 ns resolution); the API used is recorded in RESULTS.md.
- REQ-007: M5 (traversal) is measured as defined in RM on the shared start lists.
- REQ-008: M6 (SQLite built from the loaded store) is measured as defined in RM with Microsoft.Data.Sqlite, `:memory:` and file, using the shared SQL definitions in `spike/perf/sql/` unchanged: `rss_delta` is `VmRSS` after the build minus before the build, both read after a full GC as in M2; `file_size` (database plus `-wal` and `-journal` files) is written for `sqlite-file`; every result records `sqlite_version()`.
- REQ-009: Correctness (RM 9.4, all checks outside every timed region):
  - entity counts after every load equal `expected/counts.json`;
  - byte identity: serializing an unchanged shard reproduces it byte for byte under the canonical encoding of RM 5, in the M3 job of run 1 on `samples/byte-identity.txt` (64 shards per s1m and s12m dataset), and, because M3 does not run at s10k and s100k, by the untimed command `spike-bench check-identity <dataset_dir>...` outside the matrix (like `scripts/check_sql.py`) over every shard of every s10k and s100k dataset, run in the smoke phase;
  - writes: before every applied change (M3, M4b, M4c, M6w) the entity's current `updated` equals the entry's `old`, else `failed`; the first 10 shards written by M3, M4c and M6w equal the expected bytes of RM 6.4 after all earlier writes of the job to that shard;
  - queries: for every start node, the visited counts of M5 and M6 equal `expected/visited.jsonl`; after ready, M6c and M6c-o check the first 10 ids of `start/neighbours.txt` against it, and `changed_shards` equals `changes`.
  A failed check gets a benchmark-written `failed` record with the reason and exit code 3.
- REQ-010: Every benchmark process appends its records to the job's `records_path` (RM 9.3), one compact JSON line each, with all fields of RM 12; the identity and series fields are copied from the job. It leaves the launcher fields null (RM 9.3 step 6, RM 9.3 "Records written by the benchmark"): `params.limit_bytes`, `peak_pss_bytes`, `peak_rss_bytes`, `peak_hwm_bytes`, `machine_load`, `cached_share`, `bench_commit` and `override`. The launcher fills them, validates the records and appends them to the batch file `spike/perf/results/csharp/<host-run>/<yyyyMMddTHHmmssZ>-<label>.jsonl` (RM 12.1), and `remote_run.py` copies them back to nxt. The benchmark writes its own `failed` records (exit code 3); the launcher writes `stopped`, `skipped` and the other `failed` records. `spike/perf/results/csharp/RESULTS.md` is generated by a script that has a `--check` mode; it summarizes all measurements, gives the threshold verdicts T1 to T6 per host run, ratio, shard width, variant and library for s1m and s12m and for all three D2 models (hybrid values labelled as an approximation), reports T1 a second time including M1b per library, names a difference between the SQLite versions of the two languages as a known limitation, records the `stat` API of REQ-006 and the `FileSystemWatcher` buffer size of REQ-011, and lists findings and anomalies.
- REQ-011: M4b (reload one shard) and M4c (watcher latency, with `FileSystemWatcher`, `lib` = `fsw`) are measured as defined in RM. M4c matches the first event whose path or destination path (`Renamed` events: `FullPath`) is the shard file; `Created` and `Changed` events of `<shard>.tmp` do not count. The watcher's `InternalBufferSize` is set explicitly; its value and any buffer overflow (`Error` event) are recorded in RESULTS.md.
- REQ-012: M6d (SQLite-only model; C# parses the JSONL and inserts through the shared prepared statements) and M6w (SQLite write path) are measured as defined in RM, `:memory:` and file. M6d writes `rss` (`VmRSS` after ready, cache `warm` only) and, for `sqlite-file`, `file_size`.
- REQ-013: M6c (reopen a SQLite cache file and apply changed shards) is measured as defined in RM, with the shared SQL definitions; its stat sweep uses the exact `stat` of REQ-006.
- REQ-014: M6c-o (load the object store from an existing SQLite cache file and apply changed shards) is measured as defined in RM, with the shared SQL definitions; its stat sweep uses the exact `stat` of REQ-006.

### Acceptance Criteria

- [ ] ACC-001: The benchmark builds and runs on all three hosts through the launcher and watchdog with identical SDK and package versions (checked against `results/env/<host>.json`).
- [ ] ACC-002: The results are complete per RM 13 (`csharp` rows): every cell of every row, expanded over ratios, host runs, sizes, widths, series and runs, has an `ok` record for every required metric or a covering `stopped`, `skipped` or `failed` record (RM 12.2); the completeness self-check of Task 145.140 reports no missing cell before the final pull request.
- [ ] ACC-003: Both validation libraries pass the invalid-line fixture check, or the `failed` record (`fixture check: <case>`) is written and their timings are excluded.
- [ ] ACC-004: M3, M4 (both parts), M4b and M4c results exist for s1m and s12m (M4b for all sizes), both shard widths, all ratios and host runs, in the variants of Design Notes (or a recorded stop, skip or failure with reason).
- [ ] ACC-005: M5 and M6 results exist for all sizes, ratios and host runs with 3-character shards; M6d, M6w, M6c and M6c-o results exist for all sizes, ratios, both shard widths and all host runs (or a recorded stop, skip or failure with reason).
- [ ] ACC-006: All correctness checks of REQ-009 pass, including `check-identity` over all s10k and s100k datasets, the `old` checks, the first-10-shards write checks and the M6c and M6c-o checks after ready; any failure is fixed or recorded as a finding before RESULTS.md is final.
- [ ] ACC-007: RESULTS.md contains a verdict for every applicable threshold, host run, ratio, shard width, variant, library and D2 model, `make` and `--check` of its generator script agree, and the owner has reviewed it.
- [ ] ACC-008: `check_results.py spike/perf/results/csharp` reports 0 problems; it enforces the result schema, exactly the 8 `params.runtime` keys of RM 11 (`runtime_version`, `gc_server`, `gc_concurrent`, `tiered_compilation`, `tiered_pgo`, `ready_to_run`, `processor_count`, `gc_no_affinitize`), `sqlite_version` set on `ok` records of `sqlite-mem` and `sqlite-file` and null on all other variants, and M2 only from M1 warm jobs. The completeness self-check of Task 145.140 also checks the values the checker does not: `params.gc` `workstation` or `server` (matching the variant), `parser` `system-text-json` (null for M4), `workers` 0, and `threads` per REQ-002.
- [ ] ACC-009: Process contract: `spike-bench run <job.json>` reads all job fields, copies the identity and series fields into every record, writes the ready signal exactly once at the measurement-specific point of RM 9.3, writes `t1` from the same clock read, and exits 0 or 3 (3 with at least one benchmark-written `failed` record); an s10k smoke batch over every measurement completes with 0 `failed` records caused by the launcher contract (no ready signal, `t1` mismatch, invalid records, prep-cache failed).
- [ ] ACC-010: The `prep-cache` job (RM 9.6) builds a cache that the launcher accepts (exit code 0, `cache_db` exists, no non-empty `cache.db-wal`), tested with the launcher at s10k, and every M6c and M6c-o job runs on a prepared cache.
- [ ] ACC-011: Quick summaries (a) (after the s10k smoke and probe runs, before the full runs) and (b) (after the first complete host run, per measurement group) per RM 15 are reported to the owner.
- [ ] ACC-012: All smoke, probe and full runs follow TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (joint run schedule).
- [ ] ACC-013: The final pull request is merged into `dev` with a merge commit (not a squash), so every `bench_commit` of the committed results stays reachable.

### Scope

#### Included

- C# measurements M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o, the `prep-cache` job and the untimed `check-identity` command.
- The C# batch files and their check against RM 13.
- Raw results and the C# results report.

#### Explicitly Out Of Scope

- Everything FEAT feat-3-spike-base provides (data, lists, expected counts, SQL, skeleton, toolchains, launcher, run infrastructure, M7).
- Schema-validation libraries that generate code at build time (for example Corvus.JsonSchema): they contradict REQ 7875b04d-3141-4c52-a613-78c4dcf952ed (new types without code deployment).
- Embeddings, REST, MCP, storage providers and attachments.
- Production code quality and reuse of spike code in the product.
- The comparison and the DECs (FEAT feat-4-spike-cmp).

### Dependencies

#### Depends On

- FEAT feat-3-spike-base, Task 160.110: the final pull request PR #6 is merged into `dev` (f91eec6); the intermediate pull request PR #5 was merged before (dbb6c02). The contract after Phase 170 of FEAT feat-3-spike-base (RM as of f91eec6) is the baseline of this plan.
- TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0: the joint run schedule, binding for the runs of Phase 150.

#### Blocks

- FEAT feat-4-spike-cmp: needs RESULTS.md (Task 160.110).

### Design Notes

**Variants (`lang` = `csharp`; names follow the naming scheme in RM 12.3):**

| Variant | Meaning | Measurements |
|---|---|---|
| `st` | single-threaded load, workstation GC | M1, M1b, M2, M3, M4 (s: stat sweep, single shard; no series), M4b, M4c, M5 |
| `par` | parallel load, workstation GC | M1, M1b, M2, M4 (h: full hash sweep; cache cold and warm) |
| `par-sgc` | parallel load, server GC (`DOTNET_gcServer=1`) | M1, M1b, M2 |
| `sqlite-mem`, `sqlite-file` | SQLite `:memory:` / file, workstation GC | M6, M6d, M6w; M6c and M6c-o (file only, cache × changes 1, 10, 100) |

M1b libraries (`lib`): `jsonschema-net`, `njsonschema`; M4c library: `fsw`. Every variant gets its own verdicts; none is chosen as the representative of the language (FEAT feat-4-spike-cmp).

**Runtime settings (recorded in `params`):** release build; tiered compilation and TieredPGO at their defaults; no ReadyToRun; concurrent GC at its default; the GC mode chosen per process by `DOTNET_gcServer`; every repetition in a new process started by the launcher, so T1 includes runtime start and JIT.

**Process contract (RM 9.3):** the command is `spike-bench run <job.json>`; the existing `env` and `check-sql` commands stay, and `check-identity <dataset_dir>...` is added. The benchmark reads every job field (`job_id`, `lang`, `variant`, `lib`, `measurement`, `host`, `host_run`, `size`, `ratio`, `shard_chars`, `run`, `series`, `parallelism`, `seed`, `dataset_dir`, `data_dir`, `work_dir`, `cache_db`, `records_path`, `spike_perf_dir`) and copies the identity and series fields into every record. It asserts `Stopwatch.Frequency == 1_000_000_000` at start. It writes the ready signal exactly once: M1 after the index phase, M1b after validation, M6d after the indexes exist, M6c after the reconcile, M6c-o after the changed shards are applied, all others after the setup load (before the measured operations); `t_ready_ns` is one `Stopwatch.GetTimestamp()` read, written as `ready <t_ready_ns>\n` to the descriptor `GRAPHMGR_SPIKE_READY_FD`, and `t1` = `(t_ready_ns - GRAPHMGR_SPIKE_T0_NS) / 1e6` comes from that same read (the launcher fails the job above 0.002 ms difference). Exit code 0 on success; 3 for a detected failure, with at least one benchmark-written `failed` record.

**Prepared caches (`prep-cache`, RM 9.6):** a job with `measurement` = `prep-cache` builds `cache_db` with the M6d file procedure from `data_dir` (the dataset itself), fills the `shard` table from the exact `stat` (`st_size`, `st_mtime_ns`) of the shard files, runs `PRAGMA wal_checkpoint(TRUNCATE)` (or switches to `PRAGMA journal_mode = DELETE`) after the last write, disposes every connection and calls `SqliteConnection.ClearAllPools()`, and exits 0 without ready signal and without records.

**Implementation notes:** ids as `Guid`, written as lowercase `D` format; timestamps kept as the raw 24-character strings (UTF-8 bytes), as RM 5 requires, never parsed into `DateTimeOffset` and reformatted; optional keys left out, never written as `null`; type strings interned; `attrs` kept as raw UTF-8 JSON with one shared instance for empty `{}`. Parsing with `Utf8JsonReader`, writing with `Utf8JsonWriter` with an encoder that follows the canonical encoding of RM 5. In parallel loading, parse time is the wall time of the parallel parse phase and index time the wall time of merging the per-shard results into the global indexes. `stat` (decision 3) is called through P/Invoke for M4 (s), `prep-cache`, M6c and M6c-o.

**Reuse of base code:** the helpers of `spike/perf/dotnet/SqlCheck.cs` (SQL file loading, prepared inserts, canonical row serializer, hard-link helper) may be reused: they are base code of FEAT feat-3-spike-base in this spike's own project, not another spike's code. Its `MtimeNs` helper (100 ns resolution) is not used for the measured stat sweeps (REQ-006). `scripts/check_sql.py` and `spike-bench check-sql` are the reference for the build procedure, the M6w read-back and the M6c reconcile.

**Schema validation:** JsonSchema.Net works on `System.Text.Json`, so each entity, including its raw `attrs`, is parsed into a validation form first; NJsonSchema works on Newtonsoft.Json, so each line is parsed a second time. Both costs are part of M1b, because they are what using that library means, and are also reported separately where they can be separated.

**Batches (decision 8, RM 9.3):** the batch files live in `spike/perf/dotnet/batches/`, one per batch label, with `host_run` set at submission (`remote_run.py run --host-run`). Groups (labels): `cs-m1` (M1; M2 comes from its warm jobs), `cs-m1b-<variant>-<lib>` (one per variant × library), `cs-write` (M3, M4, M4b, M4c), `cs-query` (M5, M6), `cs-sqlite` (M6d, M6w, M6c, M6c-o); split further only at configuration boundaries (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0). A check expands the `csharp` rows of RM 13 and compares them with the batch files; the same tool checks result completeness (ACC-002, ACC-008).

**Layout:**

```
spike/perf/dotnet/            C# benchmark (skeleton from FEAT feat-3-spike-base)
spike/perf/dotnet/batches/    batch files and their RM 13 check
spike/perf/results/csharp/    <host-run>/<yyyyMMddTHHmmssZ>-<label>.jsonl, RESULTS.md
```

**Risks:**

- NJsonSchema may not pass the fixture check on the draft 7 copy (then `failed` and excluded).
- The 30-minute cap may stop NJsonSchema (or JsonSchema.Net) at s12m; s12m is the largest size, so only its runs 2 and 3 are skipped; worst case of M1b about 50 h per host run (RM 15).
- The memory at s12m is unknown. The memory limit is computed per job by the launcher (RM 9.7: `MemAvailable` minus 5 % of `MemTotal`, before T0); a job that exceeds it is recorded as stopped, which is itself a finding for D1 and D2. Only memory-limit stops whose PSS peak is within 5 % of the limit are rerun (once); stops for low system memory are not.
- The .NET GC does not know the PSS limit of the watchdog; `par-sgc` uses one server-GC heap per logical CPU (120 heaps on jsys0), so its memory may be much higher than `par` and hit the limit first (recorded as stopped, a finding).
- Disk use of the prepared SQLite caches: one `cache.db` per dataset and language under `sqlite-cache/csharp/`; on jsys1 `/work` has about 77 GB free. Mitigation: measured in the probe runs (Task 150.111), projected per host, and deleted per dataset by hand between batches (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0).

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; data-driven JSON Schemas (the reason for M1b and for excluding build-time code generation).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; revisited by D2 and D5.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; revisited by D4.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; revisited by D3.

### Task List

#### Phase 100: Preparation

- [x] Task 100.100: Create branch `feat-1-spike-cs` from the current `dev` (which contains the merged final pull request PR #6 of FEAT feat-3-spike-base, f91eec6).
- [x] Task 100.110: Fill the C# skeleton `spike/perf/dotnet/` with the process contract of Design Notes (ACC-009): `spike-bench run <job.json>` (keeping `env` and `check-sql`); read all job fields; copy the identity and series fields into every record; assert `Stopwatch.Frequency == 1_000_000_000`; write the ready signal `ready <t_ready_ns>\n` to `GRAPHMGR_SPIKE_READY_FD` exactly once, at the measurement-specific point (M1 after indexing, M1b after validation, M6d after the indexes, M6c after the reconcile, M6c-o after apply, all others after the setup load); `t1` from the same clock read; exit 3 with at least one benchmark-written `failed` record for detected failures. Every parallel step uses exactly `P` = `job.parallelism` workers (`MaxDegreeOfParallelism`) and records `params.threads` = `P` (REQ-002).

#### Phase 110: In-Memory Store, Load and Memory (M1, M2)

- [x] Task 110.100: Implement the JSONL parser and the in-memory store (REQ-002), with timestamps as raw 24-character strings.
- [x] Task 110.110: Implement the M1 load benchmark, cold and warm, in the variants `st`, `par` and `par-sgc` (REQ-003).
- [x] Task 110.120: Implement M2 inside the warm M1 job for all three variants: after ready, `GC.Collect(2, GCCollectionMode.Forced, true, true)`, then the records `rss` and `managed_heap` with `measurement` = `M2` (REQ-003); no M2 configuration in any batch.
- [x] Task 110.130: Implement the result writer that appends records to `records_path` with `params`, leaving the launcher fields null (REQ-010, ACC-008).
- [x] Task 110.140: Implement the entity-count check after load (REQ-009).

#### Phase 120: Schema Validation (M1b)

- [x] Task 120.100: Implement the fixture check (`failed` with `fixture check: <case>`) and M1b for JsonSchema.Net and NJsonSchema in all load variants, warm only, with preparation and conversion metrics (REQ-004).

#### Phase 130: Writes and Change Detection (M3, M4)

- [x] Task 130.100: Implement the canonical shard serializer, the byte-identity check of the M3 job (run 1, sample list) and the untimed command `spike-bench check-identity <dataset_dir>...` for all s10k and s100k datasets (REQ-009).
- [x] Task 130.110: Implement M3 (REQ-005): `m3-nofsync` on `data_dir`, release the store, fresh untimed setup load from `<work_dir>/data-fsync/` (created by the launcher), `m3-fsync` there; the `old` check before every change and the first-10-shards check per series (REQ-009).
- [x] Task 130.120: Implement M4, both parts (REQ-006): part (s) in `st` without a series, with the exact `stat` through P/Invoke; part (h) in `par` with `P` workers.

#### Phase 140: Traversal and SQLite (M5, M6)

- [ ] Task 140.100: Implement M5 over the start lists (REQ-007).
- [ ] Task 140.110: Implement M6 with the shared SQL definitions, `rss_delta` after a full GC and `file_size` for `sqlite-file` (REQ-008), with `scripts/check_sql.py` and `spike-bench check-sql` as the reference.
- [ ] Task 140.120: Implement the check of M5 and M6 against `expected/visited.jsonl` (REQ-009).

#### Phase 145: Change Reaction and SQLite Models (M4b, M4c, M6d, M6w, M6c, M6c-o)

- [ ] Task 145.100: Implement M4b and M4c (REQ-011): the `old` check before every applied change, the first-10-shards check for M4c, the M4c event matching rule (path or destination path is the shard; `.tmp` `Created`/`Changed` events do not count) and the explicit `InternalBufferSize`.
- [ ] Task 145.110: Implement M6d and M6w (REQ-012), with `scripts/check_sql.py` and `spike-bench check-sql` as the reference: M6d `rss` (warm) and `file_size` (file); M6w with the `old` check before every change and the first-10-shards check (REQ-009).
- [ ] Task 145.115: Implement the `prep-cache` job (RM 9.6, Design Notes): build `cache_db` with the M6d file procedure from `data_dir`, fill `shard` from the exact `stat`, `PRAGMA wal_checkpoint(TRUNCATE)` (or `journal_mode = DELETE`), dispose every connection and call `SqliteConnection.ClearAllPools()`, exit 0 without ready signal and records. Test it with the launcher at s10k (ACC-010).
- [ ] Task 145.120: Implement M6c (REQ-013), with `scripts/check_sql.py` as the reference for the reconcile; after ready, check the first 10 ids of `start/neighbours.txt` and `changed_shards` = `changes` (REQ-009).
- [ ] Task 145.130: Implement M6c-o (REQ-014); after ready, check the first 10 ids of `start/neighbours.txt` and `changed_shards` = `changes` (REQ-009).
- [ ] Task 145.140: Write the batch files in `spike/perf/dotnet/batches/` (groups of Design Notes, decision 8) and an s10k smoke batch over every measurement, plus a check that expands the `csharp` rows of RM 13 and compares them with the batch files: no M2 rows; M5 and M6 at width 3 only; M4 (s) in `st` without a series; M4 (h) in `par` with cold and warm; M6c and M6c-o in `sqlite-file` with cache × changes 1, 10, 100; M1b warm only. The same tool checks result completeness against RM 13 and the `params` values of ACC-008.

#### Phase 150: Runs

- [ ] Task 150.100: Smoke run of all measurements at s10k on nxt through the remote run tool with `--snapshot` (not committed), and `check-identity` over all s10k and s100k datasets; fix issues.
- [ ] Task 150.110: Smoke run at s10k on jsys0 and jsys1 through the remote run tool with `--snapshot`, not committed (ACC-001, ACC-009).
- [ ] Task 150.111: Probe runs with `--snapshot` (not committed): s100k and one s1m dataset per measurement group; measure the prepared cache size (s100k and one s1m) and project the cache disk use per host (jsys1 `/work`: about 77 GB free).
- [ ] Task 150.112: Quick summary (a) per RM 15 after the smoke and probe runs: measured time per group (M1b and the rest) and per host against the C# estimate (about 17 h per host run, M1b about 5 h, worst case about 50 h), the updated projection for both RM 15 tables, the projected hours per batch and the cache disk use; to the owner before the full runs (ACC-011).
- [ ] Task 150.114: Follow TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (joint run schedule) for every smoke, probe and full run; it is binding for this spike (ACC-012).
- [ ] Task 150.116: First full host run, per the schedule (jsys0 or jsys1, in parallel with the other), batch by batch; delete the prepared caches per dataset after their last M6c/M6c-o configuration.
- [ ] Task 150.118: Quick summary (b) per RM 15 after the first complete host run, per measurement group (M1b and the rest), with the updated projection per host; to the owner (ACC-011).
- [ ] Task 150.120: The remaining host runs, per the schedule (the other jsys host, then `nxt` and `nxt-w8` on nxt in owner-named windows), one benchmark per host at a time; delete the prepared caches per dataset after their last M6c/M6c-o configuration.

#### Phase 160: Report

- [ ] Task 160.100: First run `remote_run.py hashes --record ...` (cross-host hash check); then run the completeness self-check of Task 145.140 against the `csharp` rows of RM 13 and `check_results.py spike/perf/results/csharp` (ACC-002, ACC-008); then generate `results/csharp/RESULTS.md` with its script (`--check` passes) (REQ-010).
- [ ] Task 160.110: Owner review of RESULTS.md; open a pull request into `dev` and merge it after approval with a merge commit, not a squash, so `bench_commit` stays reachable (ACC-013).

## Progress

### Current Status

**As of 2026-12-13**: Phases 100 (2f80b05), 110 (533cf10), 120 (71249d1) and 130 done (Phase 130 not yet committed). `spike/perf/dotnet/` has the process contract of `spike-bench run <job.json>`, the reusable in-memory store with its JSONL parser and a per-shard hook (`Store.cs`), M1 with M2 in the warm job plus the entity-count check (`Load.cs`), M1b with the fixture check for `jsonschema-net` and `njsonschema` (`Validation.cs`), the canonical serializer, the byte-identity check and `spike-bench check-identity` (`Canonical.cs`), the reusable write path with the `old` and first-10-shards checks (`Writes.cs`), the exact `stat` and directory `fsync` by P/Invoke (`Posix.cs`), and M3 and M4 (`Change.cs`); `check-identity` passes on all 12 s10k and s100k datasets. M4b, M4c, M5, M6, M6d, M6w, M6c, M6c-o and `prep-cache` still write a `failed` record with exit code 3. The runs follow TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0. Next: Phase 140 (Tasks 140.100 to 140.120).

### Blockers

- [x] Owner review of this plan: approved on 2026-12-13 together with the other spike plans (FEAT feat-3-spike-base, Decisions Made, "Owner approval of the plan").
- [x] FEAT feat-3-spike-base Task 140.120 merged into `dev`: PR #5, dbb6c02 (and the final PR #6, f91eec6).

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 22:54:56.733+01:00 - Phase 130 done: canonical serializer, M3 and M4

Task 130.100: `Canonical.cs` holds `CanonicalSerializer` (one `Utf8JsonWriter` with `JavaScriptEncoder.UnsafeRelaxedJsonEscaping`, compact, reset per line; keys in the order of RM 4.5; `description` and `ref` left out when absent; ids written in lowercase `D` format; timestamps written as their raw 24 bytes; `attrs` written raw with `WriteRawValue`; `\n` after every line). It also holds `ByteIdentity` (serializes shards from the store and compares them with the files) and the untimed command `spike-bench check-identity <dataset_dir>...` (setup load, count check, byte identity of every shard; one `PASS`/`FAIL` line per dataset; exit code 1 on any failure). Run 1 of every M3 job checks `samples/byte-identity.txt` before the first write. Task 130.110: `Writes.cs` is the reusable write path for M3, M4c and M6w. `WriteEntry.ReadList` reads a write list. `ShardWriter.Check` is the untimed `old` check: the entity exists, has the entry's kind and shard, and its `updated` equals `old`. `ShardWriter.Apply` is the timed operation: set `updated`, serialize the shard, then `WriteTemp` (`<shard>.tmp` through `File.OpenHandle` and `RandomAccess.Write`; with fsync also `RandomAccess.FlushToDisk`, which is `fsync`) and `Replace` (`File.Move` with overwrite, which is `rename(2)`; with fsync also an `fsync` of the directory). M4c can take `t_w` between `WriteTemp` and `Replace`, and M6w can pass its own bytes to `WriteTemp`. `ShardWriter` refuses a data directory that is the dataset directory (same `st_dev` and `st_ino`). `WriteCheck.AfterWrite` is the untimed check of the first 10 distinct shards of a series against the expected bytes of RM 6.4: the original bytes from `dataset_dir` with every write of the series to that shard applied by byte replacement. `Change.cs` M3 (`st`): setup load from `data_dir`, ready, count check, byte identity (run 1), then series `m3-nofsync`. Then the store is released (forced compacting GC) and the fresh setup load from `<work_dir>/data-fsync/` is followed by a count check and series `m3-fsync`. The records are `write_*` per `fsync` × `kind`; per entry, the time runs from before the mutation to after the rename (with fsync, after the directory fsync). Task 130.120: M4 part (s) runs in `st` without a series. It takes the known shard file list once, encodes the paths once, then signals ready. Then 1 000 sweeps of glibc `stat` per file (`st_size` and `st_mtime_ns` kept per file, `stat_sweep_*`), then 100 timed read-and-hash runs (XXH3-64, `System.IO.Hashing.XxHash3`, 1 MiB chunks) of the median shard, which is the file at index `floor(n/2)` when all files are sorted by size, then path (`hash_one_*`), and `shard_files`. Untimed, the result of `stat` must agree with `FileInfo` (exact size, mtime to 100 ns). M4 part (h) runs in `par`, cache `cold` or `warm`. It signals ready after the shard list, then does one `Parallel.For` with `P` workers over all files (each worker has its own `XxHash3` and buffer), giving `hash_sweep` and `hash_bytes`. Untimed, `hash_bytes` must equal `node_bytes + edge_bytes` of `expected/counts.json`. strace confirms the syscalls: glibc `stat` is the `newfstatat` syscall (as Python's `os.stat`). A write is `openat`, `pwrite64`, (`fsync`), `close`, `rename`, then (`open(O_DIRECTORY)`, `fsync`, `close`). .NET adds `flock(LOCK_SH)`/`flock(LOCK_UN)` around the file handle (its FileShare emulation) and one `lstat` in `File.Move`.

Gate (`$GRAPHMGR_SPIKE_DATA/tmp/feat1-gate-130/`, `run.sh` re-runs it under `bench.lock`): `dotnet restore --locked-mode` and `dotnet build -c Release --no-restore --no-incremental` gave 0 warnings and 0 errors, and `packages.lock.json` is unchanged. `spike-bench env` and `check-sql` on s10k-r5-c3 pass. `check-identity` over all 12 s10k and s100k datasets: 12 of 12 pass. The launcher batch was M3, M4 (s) and M4 (h) cold and warm at s10k for all ratios and both widths, plus s1m-r5-c3 (M3 run 1 checks the 64-shard sample). It gave 1 015 `ok` records, 0 `failed`, and `check_results.py` reported 0 problems. The job logs show the byte-identity line of every run-1 M3 job and the first-10-shards line of every series. The sha256 of all shard and write-list files of the datasets used is the same before and after the batch (24 441 files). Negative test, on a temporary hard-linked dataset root via `--dataset-root`: with a wrong `old` in `m3-fsync.jsonl` (s10k-r5-c3), every job gave the `failed` record `old check: m3-fsync seq 0: ...`. With one `name` written with a `\u` escape in the first shard M3 writes (s10k-r5-c2), run 1 gave `byte identity: nodes/30.jsonl: differs at byte 162 ...` and runs 2 to 5 gave `write check: m3-nofsync seq 0: ...`. Every job exited with code 3, and `check_results.py` reported 0 problems. Timings on nxt (run 1, not measured runs), s1m-r5-c3: M3 without fsync `write_p99` 0.21 ms (node) and 0.62 ms (edge); with fsync 6.9 ms and 7.6 ms; M4 (s) `stat_sweep_p50` 4.7 ms (8 192 files), `hash_one_p50` 0.40 ms; M4 (h) `hash_sweep` 172 ms cold and 78 ms warm (284 MB, 24 workers).

#### 2026-12-13 22:34:20.675+01:00 - Phase 120 done: M1b and fixture check

Task 120.100: `Validation.cs` implements M1b in `st`, `par` and `par-sgc`, cache `warm` only, for `jsonschema-net` (JsonSchema.Net 9.7.2, draft 2020-12 copy) and `njsonschema` (NJsonSchema 11.6.2, draft 7 copy). Order per process: schema preparation (timed, `schema_prepare`: read and build all 14 schemas once per process, shared read-only by the `P` workers), the fixture check of RM 6.2 (untimed; a case with another verdict, or a library exception, gives one `failed` record `fixture check: <first case>`, every mismatch on stderr, exit code 3, nothing timed), then the M1 load where every shard is validated right after it is parsed, inside the worker that parsed it (`par`, `par-sgc`) or serially (`st`); ready after load and validation. `Store.Load` got an optional per-shard hook (shard and file bytes); without it (M1, setup loads) the code path is as before. Metrics: `t1`, `load_phase`, `validate_sum` (sum over shards of the validation wall time, conversion included), `schema_prepare`, `convert_sum` (sum of the conversion to the library input form), `entities_validated`; after ready the count check of REQ-009 and `entities_validated` = entities loaded; an invalid entity is a `failed` record `validation: <shard>:<line>: ...`. Conversion: `jsonschema-net` writes each parsed entity (raw `attrs` as they are) with `Utf8JsonWriter` and parses it with `JsonDocument` into a `JsonElement`, evaluated with `OutputFormat.Flag`; `njsonschema` decodes each line and parses it with Newtonsoft (`DateParseHandling.None`, so timestamps stay strings) into a `JToken`, one `JsonSchemaValidator` per shard. Fixture outcome on s10k to s100k: both libraries classify all 32 cases as expected.

Gate: `dotnet restore --locked-mode` and `dotnet build -c Release --no-restore --no-incremental` with 0 warnings and 0 errors, `packages.lock.json` unchanged; `spike-bench env` and `check-sql` on s10k-r5-c3 pass. Launcher batch under `bench.lock` (`$GRAPHMGR_SPIKE_DATA/tmp/feat1-gate-120/`): M1b warm × `st`, `par`, `par-sgc` × both libraries at s10k-r5 and s10k-r10, widths 2 and 3, M1 `st` warm at s10k-r5-c3, M1b `st` both libraries at s100k-r10-c3: 815 `ok` records, 0 `failed`, `check_results.py` 0 problems. Negative test on a copy of s10k-r5-c3 (shards hard-linked, fixture file copied, `node-email-description-null` expected `valid`) via `--dataset-root`: 10 benchmark-written `failed` records `fixture check: node-email-description-null`, exit code 3. Timings seen on nxt (medians, not measured runs, machine with other load): s100k-r10-c3 `st` `jsonschema-net` `t1` 2.33 s, `load_phase` 1.97 s, `validate_sum` 1.64 s, `convert_sum` 0.29 s, `schema_prepare` 151 ms; `njsonschema` `t1` 2.75 s, `load_phase` 2.42 s, `validate_sum` 2.13 s, `convert_sum` 0.77 s, `schema_prepare` 235 ms (M1 `st` s10k-r5-c3 `load_phase` 148 ms, as in Phase 110).

#### 2026-12-13 22:20:00.000+01:00 - Phase 110 done: in-memory store, M1, M2 and count check

Task 110.100: `Store.cs` holds the in-memory store and the shard parser (`Utf8JsonReader`, one line at a time; keys accepted in any order, the fixed order of RM 4.5 as fast path; an unknown, repeated or missing required key, a line without `\n` or trailing bytes is a `failed` record `load: <shard>:<line>: ...`). Entities are `Node` and `Edge` classes with the id as `Guid`, the type string interned, `created` and `updated` as raw 24 UTF-8 bytes in an inline `Timestamp` (never parsed), `description` and `ref` null when the key is absent, and `attrs` as the raw UTF-8 JSON of the line with one shared `{}` instance; this keeps everything the canonical serializer of Task 130.100 needs. Indexes: `ById` (`Dictionary<Guid, Entity>`, nodes and edges), `ByType` (one `HashSet<Entity>` per type, so a shard reload can remove entities in O(1)), `Out` and `In` edge lists inline in every node (exact length, in edge order; `RemoveAll` for a shard reload), and `Shards` (node shards, then edge shards, file-name order; entities in line order; `ShardsByPath`). A duplicate id or an edge end that is not a node is a `failed` record. Task 110.110: `Load.cs`, M1 in `st`, `par`, `par-sgc`, cache `cold` and `warm`, metrics `t1`, `parse_phase`, `index_phase`, `load_phase`, `entities`. Task 110.120: the warm M1 job then runs `GC.Collect(2, GCCollectionMode.Forced, true, true)` and writes `rss` (`VmRSS`) and `managed_heap` (`GC.GetGCMemoryInfo().HeapSizeBytes`) with `measurement` = `M2`. Task 110.130: the writer of Phase 100 already met REQ-010 and ACC-008 (checked again below); added `Latency` (`<q>_p50`, `_p95`, `_p99` by nearest rank with integer arithmetic, `<q>_count`) for the later phases. Task 110.140: after ready and before any `ok` record, `nodes`, `edges`, `node_types` and `edge_types` are compared with `expected/counts.json`; a difference is one `failed` record (metric `run`, reason `count check: ...`) and exit code 3.

Gate: `dotnet restore --locked-mode` and `dotnet build -c Release --no-restore --no-incremental` with 0 warnings and 0 errors, `packages.lock.json` unchanged; `spike-bench env` and `check-sql` on s10k-r5-c3 pass. Launcher batch (temporary, under `bench.lock`): M1 cold and warm × `st`, `par`, `par-sgc` at s10k-r5-c2 and s10k-r5-c3, M1 `st` warm at s100k-r10-c3 and s1m-r3-c2: 430 `ok` records, 0 `failed`, M2 records only from warm jobs, `entities` equal to `expected/counts.json`, `check_results.py` 0 problems; `par-sgc` records have `threads` 24, `gc` `server`, `parser` `system-text-json`, `workers` 0. Negative test on a temporary copy of s10k-r5-c3 with changed expected counts: 5 benchmark-written `failed` records (`count check: nodes 1666 != expected 1667; edge_types.cc 1328 != expected 1327`), exit code 3. Timings seen on nxt (not measured runs; the machine had other load): s1m-r3-c2 `st` warm about 2.0 s parse, 1.0 to 1.4 s index, 440 MiB `rss`, 317 MiB `managed_heap`; s1m-r3-c2 `par` 0.86 s parse and 0.59 s index, `par-sgc` 0.73 s and 0.46 s; one diagnostic s12m-r10-c3 `par` load 6.9 s parse, 8.4 s index, 4.7 GiB `rss`.

#### 2026-12-13 21:59:00.000+01:00 - Phase 100 done: process contract of `spike-bench run`

Task 100.100: branch `feat-1-spike-cs` exists, HEAD = `origin/dev` = 28dc309 (contains f91eec6). Task 100.110: `spike/perf/dotnet/` now has `Job.cs` (job file of RM 9.3: every field read, missing or unknown fields are a contract error, exit code 2), `Ready.cs` (one `Stopwatch.GetTimestamp()` read gives the line `ready <t_ready_ns>` on `GRAPHMGR_SPIKE_READY_FD` and `t1`; a second signal throws), `Records.cs` (record writer: compact JSON lines in RM 12.1 key order, identity and process-level series from the job, in-process series per record, `params.runtime` with the 8 keys of RM 11, launcher fields null; `failed` records also go to stderr for the launcher log) and `Run.cs` (`run` command: checks `Stopwatch.Frequency == 1_000_000_000`, `lang`, variant and the GC mode of the variant; measurement dispatch table `Measurements.All`, where Phases 110 to 145 replace the `null` entries; `CheckFailedException` or `RecordWriter.Failed` give a `failed` record and exit code 3; an unexpected exception gives exit code 1). `env` and `check-sql` are unchanged. Task 110.130 (result writer) is built here as far as the process contract needs it (`Ms`, `Count`, `Bytes`, `Failed`, `SqliteVersion`, an `M2` measurement override for the M1 warm job); Phase 110 only completes or extends it (for example the latency quantities of RM 12.2). Gate: `dotnet restore --locked-mode` and `dotnet build -c Release --no-restore` with 0 warnings and 0 errors, `packages.lock.json` unchanged; `env` and `check-sql` on s10k-r5-c3 pass; an s10k launcher batch (M1 `st` warm, M1 `par-sgc` cold, M6c `sqlite-file`) gives 15 benchmark-written `failed` records (exit code 3; `prep-cache` failed with exit code 3) and `check_results.py` reports 0 problems; with a temporary M1 stub (removed again) 30 `ok` records, every `t1` equal to the ready line.

#### 2026-12-13 21:35:00.000+01:00 - Refreshed after refinement against the feat-3 contract

Applied the refinement findings E1 to E5, G1 to G9, D3 to D7, I1, I2, I4 to I8, I10 and the owner decisions 1 to 12: record path and launcher fields (REQ-010); process contract (Task 100.110, ACC-009); `prep-cache` (Task 145.115, ACC-010); M2 in the warm M1 job (REQ-003, Task 110.120); M3 fsync series from `data-fsync/` (REQ-005, Task 130.110); `check-identity` for s10k and s100k; `old` checks, first-10-shards checks and M6c/M6c-o checks (REQ-009, ACC-006, Phases 130 and 145); exact `stat` by P/Invoke; raw timestamp strings; `P` workers; batch files and RM 13 check (Task 145.140); probes and cache size (Task 150.111); quick summaries (Tasks 150.112, 150.118, ACC-011); joint run schedule TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (Task 150.114, ACC-012); first and remaining host runs (Tasks 150.116, 150.120); hash check and completeness self-check before the report (Task 160.100); merge commit (Task 160.110, ACC-013); dependencies, blockers, risks and Design Notes updated.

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

#### 2026-12-13 22:54:56.733+01:00 - Write path, `stat` API and M4 procedure (Phase 130)

These decisions were made while implementing Phase 130 and stay within RM. (1) The `stat` API, which goes into RESULTS.md (REQ-006): P/Invoke (`DllImport`, no unsafe code) of the glibc symbol `stat` on x86_64 Linux. It fills the x86_64 `struct stat` (144 bytes; `st_size` at offset 48, `st_mtim` at 88) and gives `st_mtime_ns = tv_sec * 1e9 + tv_nsec`. The symbol `stat` exists since glibc 2.33, and the hosts have 2.43 (nxt, jsys1) and 2.35 (jsys0), so neither `__xstat` nor `statx` is needed. The syscall is `newfstatat`, the same as Python's `os.stat`. Paths are encoded once as UTF-8 with a terminating NUL when the known shard file list is taken. The process checks for x86_64 Linux, and the M4 job checks, untimed, that the result agrees with `FileInfo`. The same API serves `prep-cache`, M6c and M6c-o (Phase 145). (2) The write path uses the normal .NET file APIs: `File.OpenHandle` and `RandomAccess.Write`, `RandomAccess.FlushToDisk` for `fsync`, and `File.Move(overwrite: true)` for `rename`. P/Invoke is used only where .NET has no API: the directory `fsync`, done as `open(O_RDONLY|O_DIRECTORY)`, `fsync` and `close` per write. The `flock` and `lstat` calls that .NET adds stay in the timing, as part of what writing a file in C# costs. (3) M3 releases the first store with a forced compacting GC before the second setup load (untimed), so the two stores do not add up at s12m. The ok records are written at the end of the job, so a failed check leaves only the job's `failed` record. (4) M4 loads no store: ready is signalled after the known shard file list is taken. Hashing means reading the file and hashing it (`hash_one_*`, `hash_sweep`); files are read in 1 MiB chunks and hashed with incremental `XxHash3`, with one hasher and buffer per worker. (5) The first-10-shards check reads the original bytes from `dataset_dir`, which is never written, and checks every write of the series to those 10 shards, not only the first.

#### 2026-12-13 22:34:20.675+01:00 - M1b procedure and metrics (Phase 120)

Decided in the implementation of Task 120.100, within RM: (1) Schemas are prepared once per process (RM 10 allows "per process or worker"), before the fixture check and outside `load_phase`; the workers share the prepared schemas read-only, and the fixture check runs every schema once single-threaded before the parallel load. `schema_prepare` covers reading and building the 14 schema files. (2) `validate_sum` includes the conversion to the library input form; `convert_sum` is that part on its own (consistent with FEAT feat-2-spike-py, where `jsonschema-rs` cannot separate it). (3) `jsonschema-net` validates a `JsonElement` built from the parsed entity of the store (written with `Utf8JsonWriter`, raw `attrs` copied, then `JsonDocument.Parse`), not the original line; `njsonschema` parses each line a second time with Newtonsoft, with `DateParseHandling.None` (else timestamps become dates and fail the pattern). JsonSchema.Net uses `OutputFormat.Flag` (pass/fail only) and a local schema registry with one base URI per schema. (4) A fixture mismatch writes one `failed` record (metric `run`) whose reason names the first mismatching case, `fixture check: <case>`; all mismatches go to stderr (job log), because a second `run` record of the same cell would be a duplicate.

#### 2026-12-13 22:20:00.000+01:00 - Load procedure and store layout (Phase 110)

Decided in the implementation of Phase 110, within RM: (1) Every load has the same two phases in every variant: the parse phase reads and parses all shards into per-shard entity arrays (sequentially in `st`, with `Parallel.For` over shards and the job's `P` workers in `par` and `par-sgc`); the index phase then builds the global indexes. The known shard file list is taken before the parse clock starts, so `parse_phase` and `load_phase` start at the opening of the first file (RM 10, 12.2). (2) In the index phase, `ById` and `ByType` are built by the parent; the adjacency is built with the `P` workers in the parallel variants (step 1, over edge shards: resolve both ends; step 2, one worker per node partition `hash(id) % P`: count degrees, then fill), and with the same two steps on one thread in `st`. The lists get their exact length and the same edge order in every variant. Reason: the adjacency is bound by random memory access, and growing the lists by doubling cost up to 7 s of GC pause at s12m (s1m `st` index phase 1.7 s with doubling, 1.0 s with exact lengths; s12m `par` 13.0 s single-threaded with doubling, 8.4 s now). (3) `ByType` holds one set per type (reference equality, hashed by id), so that shard reloads (M4b, M4c, M6c-o) remove entities in O(1); `Out` and `In` hold edge references (neighbour id and type come from the edge). (4) The count check runs after ready and before the `ok` records, so a failed check leaves only the `failed` record of the job.

#### 2026-12-13 21:59:00.000+01:00 - Process-contract details (Phase 100)

Decided in the implementation of Task 100.110, within RM: (1) `params.threads` = `P` for every record of the variants `par` and `par-sgc`, 1 for all other variants (REQ-002; every measurement of these variants is parallel); `params.workers` = 0; `params.gc` from `GCSettings.IsServerGC`; `params.parser` `system-text-json`, null for M4. (2) A process whose GC mode does not match its variant (`par-sgc` needs server GC, all others workstation GC) writes a `failed` record and exits 3, so a missing `DOTNET_gcServer` cannot produce wrongly labelled results. (3) In the parallel variants the thread-pool minimum is raised to `P` if it is lower, so all `P` workers of a parallel step can start at once (`MaxDegreeOfParallelism` = `P` caps them). (4) `params.runtime.gc_concurrent` is the effective value from `GCSettings.LatencyMode` (not `Batch`); `tiered_compilation` and `tiered_pgo` come from a `DOTNET_` variable, else the runtimeconfig property, else the default `true`. (5) The process exits 3 exactly when it wrote at least one `failed` record; a measurement that returns without ready signal and without `failed` record is a programming error (exit code 1). (6) The job file is read with `JsonDocument` (no reflection-based serializer at start, which would add to T1).

#### 2026-12-13 21:35:00.000+01:00 - Owner decisions 1 to 12 on the refinement (2026-12-13)

The owner accepted all recommendations of the refinement on 2026-12-13 (relayed by the orchestrator): (1) byte identity at s10k and s100k by an untimed `check-identity` command per spike, outside the matrix like `scripts/check_sql.py`, over all s10k and s100k datasets in the smoke phase; no contract change; (2) C# keeps timestamps as the raw 24-character strings (RM 5), no `DateTimeOffset` reformatting; (3) C# reads the exact `st_mtime_ns` through P/Invoke of `stat` for M4 (s), `prep-cache`, M6c and M6c-o, and records the API in RESULTS.md; (4) the joint run schedule lives in one TSK document (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0), binding for both spikes, linked by Task 150.114 here and Task 150.117 in FEAT feat-2-spike-py; (5) schedule rules: C# first on every host; one orchestrator submits batches one after another with `--lock-wait 0` and never leaves several submissions waiting on one lock (`flock` is not FIFO); batches split only at configuration boundaries, M1b one batch per variant × library, the others grouped (M1 and M2; M3, M4, M4b and M4c; M5 and M6; M6d, M6w, M6c and M6c-o), every batch about 12 h or less; smoke runs with `--snapshot`, not committed; (6) jsys0 and jsys1 in parallel, each under its own lock, nxt last, `nxt-w8` directly after `nxt`; (7) nxt batches at most 12 h, in night or weekend windows the owner names; (8) batch files in each spike's own directory (`spike/perf/dotnet/batches/` here), with a check that expands the RM 13 rows of the spike's `lang` and compares them with the batch files; (9) prepared SQLite caches deleted per dataset by hand between batches after the last M6c/M6c-o configuration of the dataset, cache size measured in the probe runs (s100k and one s1m) and disk use projected per host (jsys1 `/work` about 77 GB free), as a risk and a task; (10) Python GC in M1b back on before validation, and the rest of the Python GC policy defined in FEAT feat-2-spike-py; (11) Python M4 (h) `cpython-pp` includes the pool start-up in the timing; (12) `nxt-w8` keeps the full matrix (S9 unchanged). Decisions 10 and 11 concern FEAT feat-2-spike-py only.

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
- [PR #5](https://github.com/dfch/biz.dfch.GraphMgr/pull/5) (dbb6c02) and [PR #6](https://github.com/dfch/biz.dfch.GraphMgr/pull/6) (f91eec6): the merged pull requests of FEAT feat-3-spike-base.

### More Information

The estimates that motivated the spike come from the 2026-12-13 design discussion; they are deliberately not repeated, so that the measured numbers are not anchored on them.
