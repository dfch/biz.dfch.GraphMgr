---
classification: null
created: '2026-12-13T11:27:27.517+01:00'
id: feat-2-spike-py
status: progress
type: feat
updated: '2026-12-13T22:39:07.729+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Python 3.14 Storage Engine

## Plan

### Overview

This throwaway spike measures the revised GraphMgr storage design (sharded JSONL files, graph held in memory, shard rewrite per write, git commits at stable states made by the user) in Python 3.14. It runs the Python part of the measurement catalogue of FEAT feat-3-spike-base (issue #3): M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o, on the shared datasets, with the shared protocol, on the four host runs `nxt`, `nxt-w8`, `jsys0` and `jsys1`, and writes the shared result format, so that FEAT feat-4-spike-cmp (issue #4) can compare it one to one with the C# spike FEAT feat-1-spike-cs (issue #1).

Python matters because SpecMgr and the current repository scaffold use it. Its main unknowns at 1M+ entities are memory per entity (dict-based objects) and parallel loading (GIL; process pool with pickling cost; the free-threaded build and its single-thread cost). It informs decisions D1 (language), D2 (in-memory model), D3 (shard width, where the language matters), D4 (change detection) and D5 (cold start, including the schema-validation library), as defined in FEAT feat-4-spike-cmp.

Everything shared (data specification, canonical encoding, measurement catalogue with exact definitions, protocol, cap and stop policy, launcher, host runs, result format and naming scheme, thresholds, datasets, start, write and sample lists, schemas, fixtures, reference visited counts, shared SQL, locked project skeleton with the 3.14t handling, toolchains, memory watchdog, remote run) is defined and provided by FEAT feat-3-spike-base and `spike/perf/README.md` (RM below); this plan does not repeat it. The joint run schedule of both language spikes is TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0.

### Requirements

- REQ-001: The Python benchmark fills the locked uv project skeleton `spike/perf/python/` of FEAT feat-3-spike-base with code, reads the shared datasets, lists, schemas, fixtures, expected counts and SQL, and runs every repetition through the remote run tool and the launcher of FEAT feat-3-spike-base, signalling "ready" when queries can be answered. Change rule (RM section 16): the intermediate pull request of FEAT feat-3-spike-base is merged, so RM, the naming scheme (RM 12.3), the metric vocabulary (RM 12.2), the expected-record matrix (RM 13), `results/schema.json` and the shared files RM defines (datasets, lists, `sql/`, the launcher contract), as well as the packages of the locked skeleton, change only by a pull request into `dev` with owner approval; a spike that needs such a change opens that pull request and does not work around RM.
- REQ-002: A Python in-memory store loads all shards into: entities by id (the parsed dicts), outgoing and incoming adjacency per node, ids by type, and entities per shard in file order (RM 10). Adjacency stores edge ids (the type is looked up from the edge) or `(type, neighbour)` pairs; `hop2` and `hop3` follow only `from`, `to` and `cc` edges (RM 10, M5). Loading runs in the variants of Design Notes; every parallel step uses exactly `P` = `job.parallelism` workers (all logical CPUs, 8 in `nxt-w8`). The effective settings are recorded in `params` of every result.
- REQ-003: M1 (load, cold and warm) and M2 are measured as defined in RM, per load variant, for every size, ratio, shard width and host run:
  - parse and index time are the wall times of the parse phase and of the index phase, in every variant;
  - in `cpython-pp` the pool uses the `forkserver` start method (set explicitly); the parse phase starts when the load starts (where the first file is opened, before the pool is started) and includes pool start with `forkserver`, worker parsing, pickling and parent unpickling, until the parent holds all parsed shards (RM 10, M1); the summed worker-side parse time is reported as `worker_parse_sum`; the index phase is the parent's merge;
  - M2 has no configuration of its own: the warm M1 job writes the M2 records (`measurement` = `M2`, `params.cache` = `warm`) after ready: `rss` = `VmRSS` after `gc.collect()` and `gc.freeze()`, whose time is `post_load_gc`; in `cpython-pp` the order after ready is pool shutdown, `gc.collect()` and `gc.freeze()`, then M2, so `rss` is the parent's `VmRSS` after pool shutdown, and T2 uses the launcher-filled `params.peak_pss_bytes` of that `rss` record, which covers the whole job's process tree.
- REQ-004: M1b (schema validation) is measured as defined in RM with `jsonschema` (2020-12 copy), `fastjsonschema` (draft 7 copy) and `jsonschema-rs` (2020-12 copy), for every size, ratio, shard width and host run, in every M1b load variant (in parallel per shard in the workers or threads of `cpython-pp` and `cpython-ft-tp`), with cache `warm` only, under the cap and stop policy. Schema preparation time (including `fastjsonschema` compile time) and, for `jsonschema-rs`, the conversion cost where separable (`convert_sum`, optional), are reported as their own metrics. Before any timing, each library must classify every line of the invalid-line fixtures exactly as expected; a library that fails this check gets a `failed` record with the reason `fixture check: <case>` (RM 6.2), and its timings are not counted.
- REQ-005: M3 (single write) is measured as defined in RM, using the shared write lists: the benchmark applies `m3-nofsync.jsonl` on `data_dir`, releases the store, does a fresh untimed setup load from `<work_dir>/data-fsync/` (the second run copy, which the launcher creates; the benchmark creates no copies) and applies `m3-fsync.jsonl` there.
- REQ-006: M4 (change detection) is measured as defined in RM: part (s), the stat sweep with `os.stat` (`st_size`, `st_mtime_ns`) on the known shard file list and the `xxh3_64` hash of one median shard, in `cpython-st`, without a series; part (h), the full hash sweep, in `cpython-pp` and `cpython-ft-tp`, with cache `cold` and `warm`. In `cpython-pp` the pool start-up is included in the `hash_sweep` timing, as in M1 (decision 11).
- REQ-007: M5 (traversal) is measured as defined in RM on the shared start lists.
- REQ-008: M6 (SQLite built from the loaded store) is measured as defined in RM with `sqlite3`, `:memory:` and file, using the shared SQL definitions in `spike/perf/sql/` unchanged: `rss_delta` is `VmRSS` after the build minus before the build, both read after a full GC as in M2; `file_size` is written for `sqlite-file`; every result records `sqlite_version()`.
- REQ-009: Correctness (RM 9.4, all checks outside every timed region):
  - entity counts after every load equal `expected/counts.json`;
  - byte identity: serializing an unchanged shard reproduces it byte for byte under the canonical encoding of RM 5, for every serializer M3 uses (orjson in `cpython-st`, stdlib `json` with compact separators in `cpython-ft-st`), in the M3 job of run 1 on `samples/byte-identity.txt` (64 shards per s1m and s12m dataset), and, because M3 does not run at s10k and s100k, by the untimed command `bench.py check-identity <dataset_dir>...` outside the matrix (like `scripts/check_sql.py`), run with both interpreters (orjson on the GIL build, stdlib `json` on the free-threaded build) over every shard of every s10k and s100k dataset in the smoke phase;
  - writes: before every applied change (M3, M4b, M4c, M6w) the entity's current `updated` equals the entry's `old`, else `failed`; the first 10 shards written by M3, M4c and M6w equal the expected bytes of RM 6.4 after all earlier writes of the job to that shard;
  - queries: for every start node, the visited counts of M5 and M6 equal `expected/visited.jsonl`; after ready, M6c and M6c-o check the first 10 ids of `start/neighbours.txt` against it, and `changed_shards` equals `changes`.
  A failed check gets a benchmark-written `failed` record with the reason and exit code 3.
- REQ-010: Every benchmark process appends its records to the job's `records_path` (RM 9.3), one compact JSON line each, with all fields of RM 12; the identity and series fields are copied from the job. It leaves the launcher fields null (RM 9.3 step 6, RM 9.3 "Records written by the benchmark"): `params.limit_bytes`, `peak_pss_bytes`, `peak_rss_bytes`, `peak_hwm_bytes`, `machine_load`, `cached_share`, `bench_commit` and `override`. The launcher fills them, validates the records and appends them to the batch file `spike/perf/results/python/<host-run>/<yyyyMMddTHHmmssZ>-<label>.jsonl` (RM 12.1), and `remote_run.py` copies them back to nxt. The benchmark writes its own `failed` records for the failures it detects (exit code 3); the launcher writes `failed` records for crashes, a missing ready signal, a `t1` mismatch, invalid records and failed preparations, and all `stopped` and `skipped` records. `spike/perf/results/python/RESULTS.md` is generated by a script that has a `--check` mode; it summarizes all measurements, gives the threshold verdicts T1 to T6 per host run, ratio, shard width, variant and library for s1m and s12m and for all three D2 models (hybrid values labelled as an approximation), reports T1 a second time including M1b per library, and lists findings and anomalies. Known limitations named there: the SQLite versions of the two languages differ; PSS sampling of large process trees may underestimate `peak_pss_bytes` (RM 9.7); the per-job memory limit on nxt varies with the owner's own work (quiet periods preferred for s12m).
- REQ-011: M4b (reload one shard) and M4c (watcher latency) are measured as defined in RM; M4c runs with both `watchdog` and `inotify_simple` (`lib` = `watchdog`, `inotify-simple`) and matches the first event whose path or destination path is the shard file (`<shard>.tmp` events do not count). M4b removes the old entities and their adjacency through dicts or sets keyed by edge id, so removal at hub persons is not O(degree); if a list-based adjacency is kept instead, its O(degree) removal cost is recorded in RESULTS.md.
- REQ-012: M6d (SQLite-only model; Python parses the JSONL and inserts through the shared prepared statements) and M6w (SQLite write path) are measured as defined in RM, `:memory:` and file. M6d writes `rss` (`VmRSS` after ready, cache `warm` only) and, for `sqlite-file`, `file_size`.
- REQ-013: M6c (reopen a SQLite cache file and apply changed shards) is measured as defined in RM, with the shared SQL definitions; its stat sweep uses `os.stat` (`st_size`, `st_mtime_ns`).
- REQ-014: An extra memory run, variant `cpython-st-slots`, with `__slots__` classes and ids as `int` (UUID as 128-bit integer) measures M1 and M2 at s1m and s12m, ratio 5, width 3, on all host runs (RM 13); it is reported as information and does not replace the main variants.
- REQ-015: M6c-o (load the object store from an existing SQLite cache file and apply changed shards) is measured as defined in RM, with the shared SQL definitions; its stat sweep uses `os.stat` (`st_size`, `st_mtime_ns`).
- REQ-016: The variant `cpython-st-json` measures M1 and M2 with the stdlib `json` parser on the GIL build, for the same sizes, ratios, shard widths and host runs as `cpython-st`, to separate the parser effect from the free-threading effect (orjson has no cp314t wheel, so the free-threaded variants use stdlib `json`; RM 3 marks the variant as needed).

### Acceptance Criteria

- [ ] ACC-001: The benchmark runs on all three hosts through the launcher and watchdog with identical interpreter and package versions (checked against `results/env/<host>.json`).
- [ ] ACC-002: The results are complete per RM 13 (`python` rows), checked with the tool of Task 150.105: every cell of every row (including `cpython-st-json` and `cpython-st-slots` at s1m and s12m, ratio 5, width 3), expanded over ratios, host runs, sizes, widths, series and runs, has an `ok` record for every required metric or a covering `stopped`, `skipped` or `failed` record (RM 12.2), with the repetitions of the protocol.
- [ ] ACC-003: All three validation libraries pass the invalid-line fixture check, or the `failed` record (`fixture check: <case>`) is written and their timings are excluded.
- [ ] ACC-004: M3, M4 (both parts), M4b and M4c results exist for s1m and s12m (M4b for all sizes), both shard widths, all ratios and host runs, in the variants of Design Notes (or a recorded stop, skip or failure with reason).
- [ ] ACC-005: M5 and M6 results exist for all sizes, ratios and host runs with 3-character shards; M6d, M6w, M6c and M6c-o results exist for all sizes, ratios, both shard widths and all host runs (or a recorded stop, skip or failure with reason).
- [ ] ACC-006: All correctness checks of REQ-009 pass, including `check-identity` over all s10k and s100k datasets with both serializers, the `old` checks, the first-10-shards write checks and the M6c and M6c-o checks after ready; any failure is fixed or recorded as a finding before RESULTS.md is final.
- [ ] ACC-007: RESULTS.md contains a verdict for every applicable threshold, host run, ratio, shard width, variant, library and D2 model, `make` and `--check` of its generator script agree, and the owner has reviewed it.
- [ ] ACC-008: `check_results.py spike/perf/results/python` reports 0 problems; it enforces the result schema, exactly the six `params.runtime` keys of RM 11 (`version`, `free_threaded`, `gil_enabled`, `gc_policy`, `gc_threshold`, `start_method`), `sqlite_version` set on `ok` records of `sqlite-mem` and `sqlite-file` and null on all other variants, and M2 only from M1 warm jobs. The tool of Task 150.105 also checks the values the checker does not: `gc_policy` = `"disable-during-load,collect-freeze-after-ready"`, `params.gc` = `disable-during-load`, `parser` null for M4 (else `orjson` or `json` per variant), `threads` and `workers` for every variant (`cpython-pp`: `threads` 1, `workers` `P`; `cpython-ft-tp`: `threads` `P`, `workers` 0; all others: `threads` 1, `workers` 0) and `start_method` `forkserver` only in `cpython-pp`.
- [ ] ACC-009: The extra `cpython-st-slots` run of REQ-014 exists for all its configurations (or a recorded stop with reason).
- [ ] ACC-010: Quick summaries (a) (after the s10k smoke and probe runs, before the full runs) and (b) (after the first complete host run, per measurement group) per RM 15 are reported to the owner.
- [ ] ACC-011: The `prep-cache` job (RM 9.6) builds a cache that the launcher accepts (exit code 0, `cache_db` exists, no non-empty `cache.db-wal`), tested with the launcher at s10k, and every M6c and M6c-o job runs on a prepared cache.
- [ ] ACC-012: Process contract: `bench.py run <job.json>` writes the ready signal exactly once with `os.write`, writes `t1` from the same clock read only for M1, M1b, M6d, M6c and M6c-o, copies the identity fields from the job, and exits 0 or 3 (3 with at least one benchmark-written `failed` record).
- [ ] ACC-013: A smoke batch over every measurement at s10k completes with 0 `failed` records caused by the launcher contract (no ready signal, `t1` mismatch, invalid records, prep-cache failed).
- [ ] ACC-014: All smoke, probe and full runs follow TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (joint run schedule).
- [ ] ACC-015: The final pull request is merged into `dev` with a merge commit (not a squash), so every `bench_commit` of the committed results stays reachable.

### Scope

#### Included

- Python measurements M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o in the variants of Design Notes, the extra `cpython-st-slots` run and the `cpython-st-json` run, the `prep-cache` job and the untimed `check-identity` command.
- The Python batch files and their check against RM 13.
- Raw results and the Python results report.

#### Explicitly Out Of Scope

- Everything FEAT feat-3-spike-base provides (data, lists, expected counts, SQL, skeleton, toolchains, launcher, run infrastructure, M7).
- PyPy, Cython, Rust extensions written for the spike, and other non-standard runtimes (`jsonschema-rs` is used as an ordinary package).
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

**Variants (`lang` = `python`; names follow the naming scheme in RM 12.3):**

| Variant | Interpreter | Parser / serializer | Mode | Measurements |
|---|---|---|---|---|
| `cpython-st` | CPython 3.14 (GIL) | orjson | single-threaded | M1, M1b, M2, M3, M4 (s: stat sweep, single shard; no series), M4b, M4c, M5 |
| `cpython-pp` | CPython 3.14 (GIL) | orjson | process pool (`forkserver`) | M1, M1b, M2, M4 (h: full hash sweep; cache cold and warm) |
| `cpython-ft-st` | CPython 3.14t (free-threaded) | stdlib `json` | single-threaded | M1, M1b, M2, M3, M4b, M5 |
| `cpython-ft-tp` | CPython 3.14t (free-threaded) | stdlib `json` | thread pool | M1, M1b, M2, M4 (h: full hash sweep; cache cold and warm) |
| `cpython-st-slots` | CPython 3.14 (GIL) | orjson | single-threaded, `__slots__` and int ids | M1, M2 (extra run, REQ-014; s1m and s12m, ratio 5, width 3) |
| `cpython-st-json` | CPython 3.14 (GIL) | stdlib `json` | single-threaded | M1, M2 (REQ-016) |
| `sqlite-mem`, `sqlite-file` | CPython 3.14 (GIL), `sqlite3` | orjson | single-threaded | M6, M6d, M6w; M6c and M6c-o (file only, cache × changes 1, 10, 100) |

The parser is recorded in `params.parser` (`orjson` or `json`; null for M4). orjson 3.13.0 is the only package excluded for 3.14t (RM 3): `cpython-ft-st` and `cpython-ft-tp` use stdlib `json` as parser and serializer, and nothing is skipped (only the launcher writes `skipped` records, for the stop policy). M1b libraries (`lib`): `jsonschema`, `fastjsonschema`, `jsonschema-rs`, available in every M1b variant; M4c libraries: `watchdog`, `inotify-simple`. Every variant gets its own verdicts; none is chosen as the representative of the language (FEAT feat-4-spike-cmp).

**Measured versions (RM 3, checked against `spike/perf/python/uv.lock` and `results/env/<host>.json`):** CPython 3.14.11 and 3.14.11t; orjson 3.13.0 (extra `gil`); jsonschema 4.26.0; fastjsonschema 2.22.3; jsonschema-rs 0.66.0; watchdog 7.1.1; inotify-simple 2.0.1; xxhash 4.1.0; SQLite 3.55.0 (`sqlite3`, both builds). `jsonschema-rs` probably cannot separate the conversion from the validation, so `convert_sum` (optional) may be absent for it.

**Process contract (RM 9.3):** the command is `bench.py run <job.json>`; `bench.py check-identity <dataset_dir>...` is added (untimed, outside the matrix). The benchmark reads every job field and copies the identity and series fields into every record. At start it asserts the GIL state of its variant (`sys._is_gil_enabled()` true on the GIL build, false on the free-threaded build); otherwise it writes a `failed` record and exits 3. It writes the ready signal exactly once, at the point of RM 9.3 (M1 after the index phase, M1b after validation, M6d after the indexes exist, M6c after the reconcile, M6c-o after the changed shards are applied, all others after the setup load): one `time.clock_gettime_ns(time.CLOCK_MONOTONIC)` read, written as `ready <t_ready_ns>\n` with `os.write` to the descriptor `GRAPHMGR_SPIKE_READY_FD`; `t1` comes from that same read and is written only for M1, M1b, M6d, M6c and M6c-o (RM 12.2). Exit code 0 on success; 3 for a detected failure, with at least one benchmark-written `failed` record.

**Imports and module layout:** each measurement imports only the modules it needs, inside its own code path (T1 includes imports, RM 9.1); the module top level stays light, and `bench.py` has a `__main__` guard, which `forkserver` requires. No module of the benchmark shadows a package or standard module (for example no `json.py`, `watchdog.py`, `sqlite3.py`, `xxhash.py`).

**GC policy (identical in all variants, recorded in `params.gc` = `disable-during-load` and `params.runtime.gc_policy` = `"disable-during-load,collect-freeze-after-ready"`; decision 10 fills in what RM 11 leaves open):**

- M1: `gc.disable()` during the load (parse and index phases); after the ready signal, `gc.collect()` and `gc.freeze()` run outside the M1 timed region (`post_load_gc`), M2 is read, and GC is turned back on with `gc.enable()` after the freeze.
- M1b (owner decision of 2026-12-13): GC is off while a shard is parsed and while the indexes are built, and on while a shard is validated. RM 10 validates each shard right after it is parsed, so per shard: `gc.disable()` before parsing the shard, `gc.enable()` before validating it, `gc.disable()` again before the next shard is parsed. This holds in the single-threaded (`st`) variants and in the `cpython-pp` workers.
- Setup loads (M3, M4b, M4c, M5, M6, M6w and the others): the same policy as M1: disabled during the load, `gc.collect()`, `gc.freeze()` and `gc.enable()` after it, untimed; GC is on during all measured operations.
- `cpython-pp` workers: each worker disables GC in its pool initializer and keeps it off while parsing; in M1b it enables GC before validating a shard and disables it again before parsing the next one; workers do not freeze (they end at pool shutdown). In the parent, the order after ready is pool shutdown, `gc.collect()` and `gc.freeze()`, then M2, then `gc.enable()`.
- `cpython-ft-tp`: GC is process-wide; the policy is applied by the main thread around the thread-pool load, as in `cpython-st`.

Every repetition runs in a new process started by the launcher, so T1 includes interpreter start and imports.

**Prepared caches (`prep-cache`, RM 9.6):** a job with `measurement` = `prep-cache` builds `cache_db` with the M6d file procedure from `data_dir` (the dataset itself), fills the `shard` table from `os.stat` (`st_size`, `st_mtime_ns`) of the shard files, runs `PRAGMA wal_checkpoint(TRUNCATE)` (or switches to `PRAGMA journal_mode = DELETE`) after the last write, closes every `sqlite3` connection explicitly with `close()` (a `with` block only commits, it does not close the connection), and exits 0 without ready signal and without records.

**Implementation notes:** entities are kept as the dicts that orjson (or stdlib `json`) returns (the idiomatic Python form); ids and timestamps stay strings; adjacency per node as a dict keyed by edge id (value: edge type and neighbour id), so M4b removes an edge in O(1) and `hop2`/`hop3` filter on `from`, `to` and `cc`. Serialization with `orjson.dumps` in the key order of the parsed dict, or `json.dumps(obj, separators=(",", ":"))` in the free-threaded variants; the canonical encoding of RM 5 was chosen so that both match it. The new `updated` value in M3 comes from the shared write list.

**Schema validation:** `jsonschema` validates the parsed dicts directly; `fastjsonschema` compiles each schema once per process or worker (compile time reported separately); `jsonschema-rs` converts each dict to its native form, and that cost is part of M1b and reported separately where it can be separated.

**Batches (decision 8, RM 9.3):** the batch files live in `spike/perf/python/batches/`, one per batch label, with `host_run` set at submission (`remote_run.py run --host-run`). Groups (labels): `py-m1` (M1 of all six M1 variants; M2 comes from the warm jobs), `py-m1b-<variant>-<lib>` (one per variant × library), `py-write` (M3, M4, M4b, M4c), `py-query` (M5, M6), `py-sqlite` (M6d, M6w, M6c, M6c-o); split further only at configuration boundaries (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0). A check expands the `python` rows of RM 13 and compares them with the batch files; the same tool checks result completeness (ACC-002) and the `params` values of ACC-008.

**Layout:**

```
spike/perf/python/            uv project (skeleton from FEAT feat-3-spike-base)
spike/perf/python/batches/    batch files and their RM 13 check
spike/perf/results/python/    <host-run>/<yyyyMMddTHHmmssZ>-<label>.jsonl, RESULTS.md
```

**Risks:**

- Memory at s12m may hit the limit on a host. The memory limit is computed per job by the launcher (RM 9.7); a job that exceeds it is recorded as stopped (larger sizes skipped; itself a finding for D1 and D2); only memory-limit stops whose PSS peak is within 5 % of the limit are rerun (once).
- orjson has no cp314t wheel (RM 3): the free-threaded variants use stdlib `json`; `cpython-st-json` separates the parser effect from the free-threading effect.
- `jsonschema` will probably hit the 30-minute cap at s12m (recorded as stopped; worst case of M1b about 130 h per host run, RM 15).
- The free-threaded build is slower single-threaded than the GIL build (measured by `cpython-ft-st`, not avoided).
- Pickling large dicts with the `forkserver` start method may dominate the process-pool load (measured, not avoided).
- orjson's or stdlib `json`'s output may differ from the canonical encoding in an unforeseen detail (found by the byte-identity checks; fallback: a small custom serializer, recorded).
- PSS sampling of large process trees (`cpython-pp`) is less frequent and may underestimate `peak_pss_bytes` (RM 9.7; a known limitation in RESULTS.md).
- On nxt the per-job memory limit varies with the owner's own work; quiet periods are preferred for s12m (a known limitation in RESULTS.md).
- Disk use of the prepared SQLite caches: one `cache.db` per dataset and language under `sqlite-cache/python/`; on jsys1 `/work` has about 77 GB free. Mitigation: measured in the probe runs (Task 150.112), projected per host, and deleted per dataset by hand between batches (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0).

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; data-driven JSON Schemas (the reason for M1b).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; revisited by D2 and D5.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; revisited by D4.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; revisited by D3.

### Task List

#### Phase 100: Preparation

- [x] Task 100.100: Create branch `feat-2-spike-py` from the current `dev` (which contains the merged final pull request PR #6 of FEAT feat-3-spike-base, f91eec6).
- [x] Task 100.110: Fill the uv skeleton `spike/perf/python/` with the process contract of Design Notes (ACC-012): `bench.py run <job.json>` with a `__main__` guard and a light module top level; read all job fields and copy the identity and series fields into every record; assert the GIL state at start-up; ready via `os.write` to `GRAPHMGR_SPIKE_READY_FD` exactly once; `t1` from the same `time.clock_gettime_ns(time.CLOCK_MONOTONIC)` read, only for M1, M1b, M6d, M6c and M6c-o; exit codes 0 and 3; imports per measurement only. Every parallel step uses exactly `P` = `job.parallelism` workers (REQ-002).

#### Phase 110: In-Memory Store, Load and Memory (M1, M2)

- [x] Task 110.100: Implement the JSONL loader and the in-memory store with adjacency keyed by edge id (REQ-002).
- [x] Task 110.110: Implement the M1 load benchmark for all load variants, cold and warm, with the phase timings (`cpython-pp` parse phase including pool start) and the GC policy of Design Notes (REQ-003).
- [x] Task 110.120: Implement M2 inside the warm M1 job (REQ-003): after ready (in `cpython-pp` after pool shutdown), `gc.collect()` and `gc.freeze()`, then `rss` and `post_load_gc` with `measurement` = `M2`, then `gc.enable()`; no M2 configuration in any batch; and the extra `cpython-st-slots` run (REQ-014).
- [x] Task 110.130: Implement the result writer that appends records to `records_path` with `params`, leaving the launcher fields null (REQ-010, ACC-008).
- [x] Task 110.140: Implement the entity-count check after load (REQ-009).
- [x] Task 110.150: Implement `cpython-st-json` (stdlib `json` on the GIL build) (REQ-016).

#### Phase 120: Schema Validation (M1b)

- [x] Task 120.100: Implement the fixture check (`failed` with `fixture check: <case>`) and M1b for `jsonschema`, `fastjsonschema` and `jsonschema-rs` in all M1b load variants, warm only, with GC turned on before validation (Design Notes) and preparation and conversion metrics (REQ-004).

#### Phase 130: Writes and Change Detection (M3, M4)

- [ ] Task 130.100: Implement the shard serializers, the byte-identity check of the M3 job (run 1, sample list) for every serializer M3 uses, and the untimed command `bench.py check-identity <dataset_dir>...` for all s10k and s100k datasets with both interpreters (REQ-009).
- [ ] Task 130.110: Implement M3 (REQ-005): `m3-nofsync` on `data_dir`, release the store, fresh untimed setup load from `<work_dir>/data-fsync/` (created by the launcher), `m3-fsync` there; the `old` check before every change and the first-10-shards check per series (REQ-009).
- [ ] Task 130.120: Implement M4, both parts (REQ-006): part (s) in `cpython-st` without a series; part (h) in `cpython-pp` (pool start-up inside the timing) and `cpython-ft-tp`, with `P` workers.

#### Phase 140: Traversal and SQLite (M5, M6)

- [ ] Task 140.100: Implement M5 over the start lists (REQ-007).
- [ ] Task 140.110: Implement M6 with the shared SQL definitions, `rss_delta` after a full GC and `file_size` for `sqlite-file` (REQ-008), with `scripts/check_sql.py` as the reference.
- [ ] Task 140.120: Implement the check of M5 and M6 against `expected/visited.jsonl` (REQ-009).

#### Phase 145: Change Reaction and SQLite Models (M4b, M4c, M6d, M6w, M6c, M6c-o)

- [ ] Task 145.100: Implement M4b (removal keyed by edge id), and M4c with both watcher libraries and the event matching rule (REQ-011); the `old` check before every applied change and the first-10-shards check for M4c (REQ-009).
- [ ] Task 145.110: Implement M6d and M6w (REQ-012), with `scripts/check_sql.py` as the reference: M6d `rss` (warm) and `file_size` (file); M6w with the `old` check before every change and the first-10-shards check (REQ-009).
- [ ] Task 145.115: Implement the `prep-cache` job (RM 9.6, Design Notes): build `cache_db` with the M6d file procedure from `data_dir`, fill `shard` from `os.stat`, `PRAGMA wal_checkpoint(TRUNCATE)` (or `journal_mode = DELETE`), close every `sqlite3` connection explicitly, exit 0 without ready signal and records. Test it with the launcher at s10k (ACC-011).
- [ ] Task 145.120: Implement M6c (REQ-013), with `scripts/check_sql.py` as the reference for the reconcile; after ready, check the first 10 ids of `start/neighbours.txt` and `changed_shards` = `changes` (REQ-009).
- [ ] Task 145.130: Implement M6c-o (REQ-015), with `scripts/check_sql.py` as the reference; after ready, check the first 10 ids of `start/neighbours.txt` and `changed_shards` = `changes` (REQ-009).

#### Phase 150: Runs

- [ ] Task 150.100: Smoke run of all measurements at s10k on nxt through the remote run tool with `--snapshot` (not committed), and `check-identity` over all s10k and s100k datasets with both interpreters; fix issues (ACC-013).
- [ ] Task 150.105: Write the batch files in `spike/perf/python/batches/` (groups of Design Notes, decision 8) and an s10k smoke batch over every measurement, plus a check that expands the `python` rows of RM 13 and compares them with the batch files (no M2 rows; M5 and M6 at width 3 only; M4 (s) in `cpython-st` without a series; M4 (h) with cold and warm; M6c and M6c-o in `sqlite-file` with cache × changes 1, 10, 100; M1b warm only; `cpython-st-slots` at s1m and s12m, ratio 5, width 3). The same tool checks result completeness (ACC-002) and the `params` values of ACC-008.
- [ ] Task 150.110: Smoke run at s10k on jsys0 and jsys1 through the remote run tool with `--snapshot`, not committed (ACC-001, ACC-013).
- [ ] Task 150.112: Probe runs with `--snapshot` (not committed): s100k and one s1m dataset per measurement group; measure the prepared cache size (s100k and one s1m) and project the cache disk use per host (jsys1 `/work`: about 77 GB free).
- [ ] Task 150.115: Quick summary (a) per RM 15 after the smoke and probe runs: measured time per group (M1b and the rest) and per host against the Python estimate (about 75 to 80 h per host run, M1b about 25 h, worst case about 130 h), the updated projection for both RM 15 tables, the projected hours per batch and the cache disk use; to the owner before the full runs (ACC-010).
- [ ] Task 150.117: Follow TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (joint run schedule) for every smoke, probe and full run; it is binding for this spike (ACC-014).
- [ ] Task 150.118: First full host run, per the schedule (jsys0 or jsys1, after the C# host run of that host), batch by batch, deleting the prepared caches per dataset after their last M6c/M6c-o configuration; then quick summary (b) per RM 15, per measurement group (M1b and the rest), with the updated projection per host, to the owner (ACC-010).
- [ ] Task 150.120: The remaining host runs, per the schedule (the other jsys host, then `nxt` and `nxt-w8` on nxt in owner-named windows), one benchmark per host at a time; delete the prepared caches per dataset after their last M6c/M6c-o configuration.

#### Phase 160: Report

- [ ] Task 160.100: First run `remote_run.py hashes --record ...` (cross-host hash check); then run the completeness self-check of Task 150.105 against the `python` rows of RM 13 and `check_results.py spike/perf/results/python` (ACC-002, ACC-008); then generate `results/python/RESULTS.md` with its script (`--check` passes), including the known limitations of REQ-010 (REQ-010).
- [ ] Task 160.110: Owner review of RESULTS.md; open a pull request into `dev` and merge it after approval with a merge commit, not a squash, so `bench_commit` stays reachable (ACC-015).

## Progress

### Current Status

**As of 2026-12-13**: Implementing; status `progress`. Phase 100 (Preparation), Phase 110 (in-memory store, M1, M2) and Phase 120 (M1b) are done: `spike/perf/python/bench_store.py` (loader and store, reused as the setup load), `bench_m1.py` (M1 in all six M1 variants, M2 in the warm job, entity-count check) and `bench_m1b.py` (fixture check and M1b with `jsonschema`, `fastjsonschema` and `jsonschema-rs` in the four M1b variants). All other measurements still write a `failed` record "not implemented" and exit 3, `prep-cache` exits 2. Next: Phase 130 (M3, M4), Task 130.100.

### Blockers

- [x] Owner review of this plan: approved on 2026-12-13 together with the other spike plans (FEAT feat-3-spike-base, Decisions Made, "Owner approval of the plan").
- [x] FEAT feat-3-spike-base Task 140.120 merged into `dev`: PR #5, dbb6c02 (and the final PR #6, f91eec6).

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 22:37:00.000+01:00 - Phase 120: schema validation (M1b)

Task 120.100 (REQ-004, REQ-009): new `spike/perf/python/bench_m1b.py`, registered for M1b in `bench.py`. Order of a job: `gc.disable()`; import the library and the parser (in T1, before `load_phase`); the parent prepares the schemas of its copy (README 6.1: `jsonschema` and `jsonschema-rs` the draft 2020-12 copy, `fastjsonschema` the draft 7 copy; `jsonschema`: `validator_for`, `check_schema`, `is_valid`; `fastjsonschema`: `compile`; `jsonschema-rs`: `validator_for`, `is_valid`) and runs the fixture check (every case of `fixtures/invalid-lines.jsonl`, parsed with the variant's parser, against `<kind>/<schema>`; a mismatch writes `failed` `fixture check: <case>` (first mismatching case; all printed to stderr) and exits 3 without ready signal and timings); then the load of M1 with a parse-and-validate chunk task (`bench_store.load` gained the optional parameters `task`, `task_extra`, `initializer`, `initargs`, `pool_gc` and `Load.extras`; M1 uses the defaults, its code path is unchanged): per shard parse, then validate in the process or thread that parsed it (schema by the line's `type`, `node/` or `edge/` by the shard directory), with GC off for parsing and on for validation (`cpython-st`, `cpython-ft-st`, `cpython-pp` workers; `cpython-ft-tp`: see Decisions Made); index phase with GC off; ready; pool shutdown, `gc.collect()`, `gc.freeze()`, `gc.enable()` (untimed). Checks after ready: no invalid entity (else `failed` `validation: <n> of <m> entities invalid with <lib>; first: <shard> line <k> (type ...)`), `entities_validated` = entities, entity counts = `expected/counts.json`; exit 3 on failure. Records: `t1`, `load_phase`, `validate_sum`, `schema_prepare` (maximum over the parent's and every worker's preparation, `fastjsonschema` compile included), `entities_validated`; `convert_sum` is not written (no library has a separable conversion step; `jsonschema-rs` converts inside `is_valid`).

Gate: `uvx ruff check --line-length 120 spike/perf/python` and `uvx ruff format --check --line-length 120 spike/perf/python` pass. Local launcher runs on nxt under `bench.lock` (scratch `GRAPHMGR_SPIKE_DATA`, `TMPDIR` and `--results-dir`, `--dataset-root` the real datasets; deleted afterwards, nothing committed): M1b s10k ratio 5, widths 2 and 3, the four M1b variants × three libraries, warm, on `nxt` and `nxt-w8`: 600 `ok` records each; s100k r5 c3 for every library in `cpython-st` and `cpython-pp` on `nxt`: 150 `ok`; s1m r5 c3 `cpython-st` `fastjsonschema` on `nxt`: 25 `ok`; every job's `t1` record equals the ready line (launcher check). Fixture check: in all 324 job logs every library classifies 32 of 32 cases as expected (14 valid, 18 invalid). Scratch copy of `s10k-r5-c3` with the expectation of `node-tag-name-empty` flipped to `valid`: every job (3 variants × 3 libraries) exits 3 without ready signal, 45 records `failed` `fixture check: node-tag-name-empty`; scratch copy with `schema_version` 2 in line 2 of `nodes/000.jsonl`: 45 records `failed` `validation: 1 of 10000 entities invalid with <lib>; first: nodes/000.jsonl line 2 (type 'email')`, exit 3. M1 regression smoke s10k r5, widths 2 and 3, `cpython-st`, `cpython-pp`, `cpython-ft-tp`, `cpython-st-json`, cold and warm: 500 `ok`. `check_results.py` on every scratch result directory: 0 problems (2 265 records, including the GC comparison of Decisions Made). After a final lint-only change (exception tuples, so that ruff passes for both target versions), a confirmation batch M1b s10k r5 c3, four variants × three libraries on `nxt`: 300 `ok`, fixture check 32 of 32 in every job, `check_results.py` 0 problems. Sanity numbers (nxt, r5 c3, medians; nxt was busy, load about 20): s100k `t1` / `validate_sum` / `schema_prepare`: `cpython-st` `jsonschema` 5.38 s / 4.80 s / 45 ms, `fastjsonschema` 0.97 s / 0.48 s / 39 ms, `jsonschema-rs` 0.90 s / 0.23 s / 2.3 ms; `cpython-pp` (24 workers) `jsonschema` 2.32 s / 20.4 s / 299 ms, `fastjsonschema` 1.76 s / 2.61 s / 379 ms, `jsonschema-rs` 2.03 s / 1.79 s / 46 ms; `cpython-ft-tp` (24 threads) `jsonschema` 6.42 s / 94.9 s / 809 ms, `fastjsonschema` 1.06 s / 2.49 s / 368 ms, `jsonschema-rs` 0.93 s / 0.79 s / 39 ms; s1m `cpython-st` `fastjsonschema`: `t1` 11.0 s, `validate_sum` 6.09 s. Observations for later phases: `jsonschema` does not scale on the free-threaded thread pool (summed validation time about 20 times the single-threaded one, slower than `cpython-st`); `validate_sum` in the parallel variants sums over busy workers and grows with contention; the launcher reports "killed 2 leftover processes" (forkserver server and resource tracker) for `cpython-pp` jobs, as in M1.

#### 2026-12-13 22:16:00.000+01:00 - Phase 110: in-memory store, M1 and M2

Task 110.100 (REQ-002): new `spike/perf/python/bench_store.py`: `shard_files` (known shard file list, `nodes/*.jsonl` then `edges/*.jsonl` in name order), `parse_shard` (one shard, lines in file order; orjson on bytes lines, stdlib `json` on the decoded text), `parse_task` (a chunk of shards in a pool process or thread, returns its own parse time), `Store` (`entities` by id, `out`/`inc` node id -> {edge id: (edge type, neighbour id)} created on a node's first edge, `by_type` type -> set of ids, `shards` relative path -> entities in file order) and `load(data_dir, variant, P)` returning the store, the phase clock reads and the pool. Task 110.110 (REQ-003): new `bench_m1.py`, registered for M1 in `bench.py`: `gc.disable()`, load, ready right after the index phase; records `t1`, `parse_phase`, `index_phase`, `load_phase`, `entities`, and `worker_parse_sum` in `cpython-pp`. `cpython-pp`: `multiprocessing.get_context("forkserver").Pool(P)` (exactly `P` processes, `gc.disable()` in the initializer), started after the parse phase begins, 4 contiguous shard chunks per worker through `imap_unordered`, results sorted by chunk; `cpython-ft-tp`: `ThreadPoolExecutor(P)` with the same chunks; index phase = the parent's merge in file order. Task 110.120: after ready the pool is shut down, then `gc.collect()` and `gc.freeze()` (`post_load_gc`), `VmRSS` (`rss`), `gc.enable()`; the warm job writes `rss` and `post_load_gc` with `measurement` = `M2` (the cold job runs the same sequence without M2 records); `cpython-st-slots` uses `Node`/`Edge` classes with `__slots__` and ids as 128-bit `int` in a `SlotStore`. Task 110.130: the writer of Phase 100 (`Bench.record`/`write`) is used unchanged; `bench_contract.py` gains `vm_rss_bytes()` and `ms()`. Task 110.140 (REQ-009): `check_counts` compares `nodes`, `edges`, `node_types`, `edge_types` and the number of distinct ids after ready; a mismatch writes `failed` records (metric `run`; M1, and M2 in the warm job), prints the reason to stderr and exits 3. Task 110.150 (REQ-016): `cpython-st-json` parses with stdlib `json` on the GIL build.

Gate: `uvx ruff check --line-length 120 spike/perf/python` and `uvx ruff format --check --line-length 120 spike/perf/python` pass. Local launcher runs on nxt under `bench.lock` (`GRAPHMGR_SPIKE_DATA` and `TMPDIR` in a scratch folder, `--dataset-root` the real datasets, scratch `--results-dir`; all deleted afterwards, nothing committed): M1 s10k ratio 5, widths 2 and 3, all six M1 variants, cache cold and warm, on `nxt` and `nxt-w8`: 740 `ok` records each (M1 plus M2 from the warm jobs), no launcher failure (ready and `t1` checks pass, count checks pass); M1 s100k r5 c3 in all six variants on `nxt`: 370 `ok`; one s1m r5 c3 `cpython-st` warm configuration on `nxt`: 35 `ok`. `check_results.py <scratch>/results`: 4 files, 1885 records, 0 problems. A scratch copy of `s10k-r5-c3` with `edges` and `edge_types.cc` raised by one: every job exits 3 with `failed` records `count check: edges 8334 != expected 8335; edge_types.cc 1328 != expected 1329` (M1 and M2 in the warm job), `check_results.py`: 0 problems. `params`: `gc` = `disable-during-load`, `runtime.gc_policy` = `disable-during-load,collect-freeze-after-ready`, `parser` `orjson` (`cpython-st`, `cpython-pp`, `cpython-st-slots`) or `json` (`cpython-ft-st`, `cpython-ft-tp`, `cpython-st-json`), `threads`/`workers` 1/0 except `cpython-pp` 1/`P` and `cpython-ft-tp` `P`/0 (`P` = 24 on `nxt`, 8 on `nxt-w8`), `start_method` `forkserver` only in `cpython-pp`. Sanity numbers (nxt, r5 c3, warm, medians): s100k `t1` / M2 `rss`: `cpython-st` 404 ms / 136 MiB, `cpython-pp` 582 ms / 139 MiB, `cpython-ft-st` 590 ms / 200 MiB, `cpython-ft-tp` 437 ms / 217 MiB, `cpython-st-json` 563 ms / 171 MiB, `cpython-st-slots` 433 ms / 109 MiB; s1m `cpython-st`: `t1` 4.58 s (parse 1.56 s, index 2.99 s), `rss` 1168 MiB, `post_load_gc` 0.86 s. Observations for later phases: the index phase dominates at s1m; stdlib `json` uses about 26 % more memory than orjson (orjson caches keys across calls, `json` memoizes keys only within one `loads` call); in `cpython-ft-tp` the index phase is slower than in `cpython-ft-st` (objects created by other threads).

#### 2026-12-13 22:05:00.000+01:00 - Phase 100: process contract skeleton

Task 100.100: branch `feat-2-spike-py` exists, based on `dev` 28dc309 (contains PR #6, f91eec6). Task 100.110 (ACC-012): `spike/perf/python/bench.py` (entry `bench.py run <job.json>`, `__main__` guard, top level imports only `sys`; dispatch table measurement -> module name, all `None` for now, modules imported with `importlib` inside `run`) and new `spike/perf/python/bench_contract.py` (`Job`: reads exactly the 20 job keys of RM 9.3 with type checks, `threads`/`workers`/`parser` per variant from `P` = `job.parallelism`; `check_gil`: build from `sys.abiflags` plus `sys._is_gil_enabled()` against the variant, at start-up and again after the measurement module import; `Bench`: `ready()` exactly once with one `CLOCK_MONOTONIC` read and `os.write`, `t1_ms()` from that read and only for M1, M1b, M6d, M6c, M6c-o, `record()`/`failed()` in RM 12.1 key order with identity and series fields from the job, the six `params.runtime` keys of RM 11 and launcher fields null, `write()` appends compact lines to `records_path`; `CheckFailed` -> `failed` record and exit 3). Exit codes: 0, 3 (the runner refuses 3 without a `failed` record and 0 without ready), 2 for usage or an unusable job file. Not yet implemented measurements signal ready, write one `failed` record (`not implemented: ...`) and exit 3; `prep-cache` exits 2.

Gate: `uvx ruff check --line-length 120 spike/perf/python` and `uvx ruff format --check --line-length 120 spike/perf/python` pass. Both interpreters start `bench.py` (usage exit 2, missing or malformed job exit 2; importing `bench` loads no other module). Local launcher runs on nxt at s10k with a scratch data directory (`GRAPHMGR_SPIKE_DATA` scratch, `--dataset-root` the real datasets, `--results-dir` scratch; deleted afterwards, nothing committed): M1 `cpython-st` warm and M1 `cpython-ft-tp` cold (3.14t venv): ready signal received in every job (t1 about 33 to 39 ms), 10 benchmark-written `failed` records (`not implemented`), `runtime` free_threaded/gil_enabled false/true and true/false, `threads` 24 in `cpython-ft-tp`; M6c `sqlite-file`: `prepare: prep-cache failed: exit code 2` (5 launcher records); GIL mismatch via `--test-command spike/perf/python/bench.py` (GIL interpreter for M1 `cpython-ft-st`, `nxt-w8`): 5 `failed` records `gil check: variant cpython-ft-st needs free_threaded=True, gil_enabled=False; got free_threaded=False, gil_enabled=True`, exit 3 without ready. `check_results.py <scratch>/results`: 2 files, 20 records, 0 problems. An ad-hoc harness confirmed that `t1_ms()` equals the value computed from the ready line and that a second `ready()` raises.

#### 2026-12-13 21:36:00.000+01:00 - Refreshed after refinement against the feat-3 contract

Applied the refinement findings E1 to E5, G1 to G11, D1 to D7, I1 to I10, I12 and I13 and the owner decisions 1 to 12: orjson as the only 3.14t exclusion and `cpython-st-json` unconditional (REQ-016, Task 110.150); record path and ownership (REQ-010); adjacency by edge id and `hop2`/`hop3` edge types (REQ-002, REQ-011); `check-identity` for s10k and s100k; process contract (Task 100.110, ACC-012); `prep-cache` (Task 145.115, ACC-011); M2 in the warm M1 job and the `cpython-pp` order after ready (REQ-003, Task 110.120); M3 fsync series from `data-fsync/` (REQ-005, Task 130.110); `old`, first-10-shards and M6c/M6c-o checks (REQ-009); GC policy including M1b, setup loads and workers; M4 (h) pool start-up timed; batch files and RM 13 check (Task 150.105); probes and cache size (Task 150.112); quick summaries (Tasks 150.115, 150.118, ACC-010); joint run schedule TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 (Task 150.117, ACC-014); smoke batch ACC-013; ACC-008 split between the checker and the batch tool; measured versions; RESULTS.md limitations and generator script; merge commit (ACC-015); dependencies, blockers and risks updated.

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

#### 2026-12-13 22:37:00.000+01:00 - M1b preparation, workers and GC in the thread pool (Phase 120)

Within the room RM 10, 12.2 and Design Notes leave (to be confirmed by the owner where marked): (1) Schema preparation = reading the 14 schema files of the library's copy and building one validator each, timed without the library import (the import is in T1, before `load_phase`, like the parser in M1); `jsonschema` also runs `check_schema`, because `jsonschema-rs` and `fastjsonschema` check the schema while building, and data-driven schemas would be checked in production. (2) The parent always prepares (it needs validators for the fixture check, which runs before any timing); the single-threaded variants reuse them, so there `schema_prepare` lies before `load_phase` (inside T1). "Once per process or worker": every `cpython-pp` worker process and every `cpython-ft-tp` pool thread prepares its own validators on its first chunk (inside `load_phase`); `schema_prepare` is the maximum over all preparations of the job, the parent's included. Reading a thread as the "worker" of `cpython-ft-tp` is a reading of RM 10 (owner to confirm; the alternative is one shared set of validators per process). (3) `cpython-ft-tp` GC (orchestrator's reading of Design Notes "applied by the main thread around the thread-pool load, as in `cpython-st`"): the main thread enables GC for the whole thread-pool stage, because validation happens throughout it and the M1b rule (owner decision of 2026-12-13) puts validation under GC, and disables it before the index phase; the threads do not toggle it, so parsing in this variant also runs with GC on. Measured alternative (GC off during the pool stage, scratch run, nxt r5 c3 medians): s100k `t1` `jsonschema-rs` 0.64 s off vs 0.93 s on, `fastjsonschema` 1.13 s vs 1.06 s, `jsonschema` 5.75 s vs 6.42 s; owner to confirm. (4) `convert_sum` is not written: no Python library has a separable conversion step. (5) An invalid entity in a real dataset is a benchmark failure (`failed`, exit 3, no timings), checked after ready together with `entities_validated` = entities and the entity counts; the fixture-check failure names the first mismatching case.

#### 2026-12-13 22:16:00.000+01:00 - Load phases, pool plumbing and count failures (Phase 110)

Within the room RM 10 and 12.2 leave: (1) the parse phase starts just before the shard directories are listed (the known shard file list is taken at load) and, in every variant, ends when all shards are parsed; the index phase then indexes the parsed shards in file order, so the single-threaded variants also separate the phases cleanly; imports of the parser and pool modules happen before the parse phase (they are in T1). (2) `cpython-pp` uses `multiprocessing.Pool` on the `forkserver` context (starts exactly `P` processes) with 4 contiguous shard chunks per worker and `imap_unordered` (load balance, fewer pickled results); `cpython-ft-tp` uses the same chunks on `ThreadPoolExecutor(P)`; `worker_parse_sum` sums each task's own wall time from opening its first shard to its last parsed line (without pickling). (3) The per-shard parse function `parse_shard` and the task function `parse_task` are shared by the parent, the processes and the threads, so M1b inserts its per-shard validation (GC toggled per shard) there. (4) The cold M1 job runs the same after-ready sequence (pool shutdown, collect, freeze, enable) without M2 records. (5) A failed count check writes only `failed` records (metric `run`; M1 and, in the warm job, M2) and no timings, since timings of a wrong load are not valid. (6) `cpython-st-slots` changes only the entity representation (`__slots__`, `int` ids, absent optional keys as `None`); strings such as types and timestamps are not interned, so the variant isolates the effect REQ-014 names.

#### 2026-12-13 22:05:00.000+01:00 - Skeleton layout and start-up checks (Phase 100)

Benchmark modules are flat files named `bench_*.py` next to `bench.py` (no module can shadow a standard module or package; `forkserver` workers find them on the inherited `sys.path`); each measurement module exposes `run(bench) -> int` and is registered in `MEASUREMENTS` of `bench.py`. To keep T1 free of contract overhead, `bench_contract.py` avoids `dataclasses`, `pathlib` and `typing` (about 20 ms of imports together) and imports `datetime`, `gc`, `sysconfig` and `sqlite3` only when the first record is built (after every timed region); stdlib `json` reads the job in every variant (orjson imports it anyway). The start-up check also asserts the build (`"t" in sys.abiflags`), not only `sys._is_gil_enabled()`, and repeats after the measurement module import (RM 3: imports must not re-enable the GIL); `params.runtime.free_threaded` still comes from `sysconfig` (RM 11). The placeholder for not yet implemented measurements signals ready before its `failed` record, so the ready path is exercised end to end; it is removed measurement by measurement.

#### 2026-12-13 21:48:00.000+01:00 - Owner decision: M1b GC toggled per shard

The owner confirmed on 2026-12-13 (relayed by the orchestrator) the reading of decision 10 for M1b: GC is on while each shard is validated and off again before the next shard is parsed, in the single-threaded variants and in the `cpython-pp` workers (Design Notes, "GC policy"). The fixed `gc_policy` value of RM 11 stays unchanged. The owner also accepted as written: the `params` value checks of ACC-008 in the tool of Task 150.105, batch splitting with label suffixes, removing smoke and probe results after quick summary (a), the shared probe and cache-size task (Task 150.112), and rules R6 and R8 of TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0.

#### 2026-12-13 21:36:00.000+01:00 - Owner decisions 1 to 12 on the refinement (2026-12-13)

The owner accepted all recommendations of the refinement on 2026-12-13 (relayed by the orchestrator): (1) byte identity at s10k and s100k by an untimed `check-identity` command per spike, outside the matrix like `scripts/check_sql.py`, over all s10k and s100k datasets in the smoke phase; no contract change; (2) C# keeps timestamps as the raw 24-character strings (RM 5); (3) C# reads the exact `st_mtime_ns` through P/Invoke for M4 (s), `prep-cache`, M6c and M6c-o (Python's `os.stat` is exact already); (4) the joint run schedule lives in one TSK document (TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0), binding for both spikes, linked by Task 150.117 here and Task 150.114 in FEAT feat-1-spike-cs; (5) schedule rules: C# first on every host; one orchestrator submits batches one after another with `--lock-wait 0` and never leaves several submissions waiting on one lock (`flock` is not FIFO); batches split only at configuration boundaries, M1b one batch per variant × library, the others grouped (M1 and M2; M3, M4, M4b and M4c; M5 and M6; M6d, M6w, M6c and M6c-o), every batch about 12 h or less; smoke runs with `--snapshot`, not committed; (6) jsys0 and jsys1 in parallel, each under its own lock, nxt last, `nxt-w8` directly after `nxt`; (7) nxt batches at most 12 h, in night or weekend windows the owner names; (8) batch files in each spike's own directory (`spike/perf/python/batches/` here), with a check that expands the RM 13 rows of the spike's `lang` and compares them with the batch files; (9) prepared SQLite caches deleted per dataset by hand between batches after the last M6c/M6c-o configuration of the dataset, cache size measured in the probe runs (s100k and one s1m) and disk use projected per host (jsys1 `/work` about 77 GB free), as a risk and a task; (10) GC in M1b turned back on before validation (disabled during load only, RM 11), GC turned back on after the freeze, setup loads with the same policy as M1, and the policy inside the `cpython-pp` workers defined (Design Notes); (11) M4 (h) `cpython-pp` includes the pool start-up in the timing, as in M1; (12) `nxt-w8` keeps the full matrix (S9 unchanged).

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
- [PR #5](https://github.com/dfch/biz.dfch.GraphMgr/pull/5) (dbb6c02) and [PR #6](https://github.com/dfch/biz.dfch.GraphMgr/pull/6) (f91eec6): the merged pull requests of FEAT feat-3-spike-base.

### More Information

The estimates that motivated the spike come from the 2026-12-13 design discussion; they are deliberately not repeated, so that the measured numbers are not anchored on them.
