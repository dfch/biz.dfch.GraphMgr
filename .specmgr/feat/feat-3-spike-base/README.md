---
classification: null
created: '2026-12-13T11:59:05.661+01:00'
id: feat-3-spike-base
status: review
type: feat
updated: '2026-12-13T21:03:26.095+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Shared Base

## Plan

### Overview

The GraphMgr storage design is being revised (design discussion 2026-12-13, not yet recorded as DEC): nodes and edges live in sharded JSONL files (`nodes/<prefix>.jsonl`, `edges/<prefix>.jsonl`, one entity per line, sorted by id), the graph is held in memory at runtime, every API write rewrites only the affected shard, and git commits happen only at stable states, made by the user, not by GraphMgr. This contradicts REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b (one git commit per API write) and the "Planned architecture" section of AGENTS.md; both are handled by FEAT feat-4-spike-cmp.

A performance spike measures this design in C# (FEAT feat-1-spike-cs, issue #1) and Python (FEAT feat-2-spike-py, issue #2); FEAT feat-4-spike-cmp (issue #4) compares both and answers the decisions D1 to D6 defined there (D6 as a feasibility check of the agreed git workflow). This feature provides everything both language spikes share, so that they measure identical bytes with the same protocol, on the same machines, with the same tool versions (each language uses its own libraries, including its own SQLite):

- the data specification, the measurement catalogue, the measurement protocol, the result record format and the thresholds (`spike/perf/README.md`);
- a deterministic data generator with JSON Schemas per type, invalid-line fixtures, query start lists, write lists, byte-identity sample lists and reference visited counts;
- the shared SQL definitions for all SQLite measurements;
- identical, pinned toolchains and locked project skeletons (C#, Python) on the three hosts nxt, jsys0 and jsys1;
- the run infrastructure (launcher, page-cache eviction, memory watchdog, remote run with one benchmark per host at a time, environment capture, result checker);
- the datasets on every host;
- the language-independent git benchmark M7, which checks the feasibility of D6 and, with both shard widths at s1m, informs D3.

### Requirements

- REQ-001: `spike/perf/README.md` documents, so that each language spike can be implemented from it without reading another spike's code:
  - the data specification (node and edge types, line format, fixed key order, type ratios per node-to-edge ratio, degree distribution, id scheme, seeds, sorting, file layout);
  - the canonical encoding of a line: compact separators; the generated data contains only printable ASCII, so no character needs escaping except `"` and `\`, and any `\u` escape a writer emits uses lowercase hex; optional keys (`description`, `ref`) are left out, never written as `null`; integers without exponent; `\n` after every line including the last;
  - the measurement catalogue with the exact definition of every measurement, including its parallelism and the rationale for measurements that run with 3-character shards only (entity order is identical at both widths, so the object store and a database built from it are identical);
  - the rule that every repetition runs in a new process started by the launcher (REQ-020), and that T1 includes process start (runtime start, JIT or imports);
  - the runtime settings every result must record (for C#: GC mode, concurrent GC, tiered compilation, TieredPGO, ReadyToRun, effective processor count; for Python: GC policy, multiprocessing start method);
  - the measurement protocol, the cap and stop policy (REQ-018) and an expected runtime per host run, including the worst case of M1b;
  - the host runs, the result record format (REQ-016) with the metric vocabulary, the `variant` and `lib` naming scheme (including optional and conditional variants such as `cpython-st-slots` and `cpython-st-json`), the `lang` values (`csharp`, `python`, `shared`) and the expected-record matrix used by the completeness check of FEAT feat-4-spike-cmp;
  - the threshold table with the variant, model and measurement each threshold judges;
  - how README.md, the naming scheme and the matrix change after the intermediate pull request: only by a pull request into `dev` with owner approval.
- REQ-002: The generator produces datasets deterministically: ids and timestamps come from a seeded pseudo-random generator (never from `Guid.NewGuid()` or the clock), the seed is fixed in README.md, and the same seed, size, ratio and shard width give byte-identical files on every host. It generates every combination of the sizes s10k, s100k, s1m and s12m (total number of entities, fixed across ratios), the node-to-edge ratios 1:3, 1:5 and 1:10, and the shard widths 2 and 3 hex characters: 24 datasets per host.
- REQ-003: The generator writes, per dataset, into the dataset directory:
  - query start lists chosen deterministically (1000 node ids for neighbour queries, 500 person ids for 2-hop and 100 for 3-hop queries, evenly spaced over the sorted ids, plus the 10 persons with the highest degree in every list);
  - a seeded write list for every measurement that writes (M3, M4b, M4c, M6w, M6c with 1, 10 and 100 changed shards, M7 with 1, 100 and 10 000 changes), each entry naming the entity, the changed field (`updated`) and the exact new value;
  - the seeded list of shards used for the byte-identity sample (64 shards per s1m and s12m dataset);

  so that every variant on every host queries, writes and checks the same entities with the same bytes.
- REQ-004: The generator writes one JSON Schema per node type and per edge type, in a layout adapted from DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (`schemas/<draft>/node/<type>.json`, `schemas/<draft>/edge/<type>.json`), in two copies that differ only in the `$schema` declaration (draft 7 and draft 2020-12). The schemas use only keywords that both drafts interpret identically (`type`, `properties`, `required`, `enum`, `pattern`, `additionalProperties`, `minLength`, `maximum`, and `items` only in its single-schema form); `pattern` uses only a portable regex subset (ASCII character classes and anchors; no lookaround, no `\d`, `\w` or `\s`). A fixture file of deliberately invalid lines (at least: wrong type, missing required field, invalid enum value, pattern violation, unknown property), each with its expected verdict, accompanies them.
- REQ-005: On each host (nxt, jsys0, jsys1) the same pinned versions are used, installed in the user's home directory without administrator rights: the .NET 10 SDK via `dotnet-install.sh` into `~/.dotnet` (on nxt too, instead of the system SDK), pinned by `global.json` without roll-forward; a pinned uv version with CPython 3.14.x and free-threaded CPython 3.14.xt of identical versions; git 2.53.x (the system git where its version equals the pin, otherwise built from source in the home directory, which is expected on jsys0).
- REQ-006: An environment capture writes `results/env/<host>.json` (CPU model and count, RAM, kernel, filesystem and mount options of the data directory, virtualization, every tool and package version, and the SQLite version of each language's binding). A run starts only if the versions match the pinned versions in `spike/perf/versions.json`; a deviation that cannot be removed is allowed only through a per-host override entry in that file, which names the reason and is copied into `env/<host>.json` and into every result of that host. The SQLite versions are recorded, not pinned: each language uses the SQLite of its own binding.
- REQ-007: All spike working files live under the per-host data directory (`GRAPHMGR_SPIKE_DATA`): datasets, repository checkouts of the remote run tool, M7 repository copies, temporary files, and on jsys1 also the NuGet and uv caches. The data directory is `~/graphmgr-spike-data` on nxt and jsys0 and `/work/graphmgr-spike-data` on jsys1. Each host generates its own datasets; a cross-host check confirms that the XXH3-64 hash of every dataset file is identical on all hosts.
- REQ-008: A memory watchdog guards every benchmark run without cgroups and without `ulimit`: every 100 ms it sums the proportional set size (PSS, from `/proc/<pid>/smaps_rollup`) of the benchmark's whole process tree and stops the tree when the sum exceeds the run's limit (the available memory at the start of the run minus 5 % of the host's total RAM); it also stops the tree when the system's available memory falls below 5 % of total RAM. The run records the limit, the PSS peak and the sampled RSS peak of the tree, and the sum of the kernel-tracked per-process peaks (`VmHWM`). A stopped run is recorded as a result with the size, the peaks and the reason, not as a failure of the spike. A run stopped within 5 % of its limit is rerun once before the stop counts as a finding.
- REQ-009: A page-cache eviction tool prepares cold-cache measurements by evicting the data files only (runtimes and libraries stay cached, as after a normal restart): `fdatasync` and then `posix_fadvise(POSIX_FADV_DONTNEED)` on every data file, no root rights; it reports the cached share of the files before and after eviction (`mincore`).
- REQ-010: A remote run tool checks out a given commit on a host (under the data directory), passes `GRAPHMGR_SPIKE_DATA`, and runs a given benchmark through the launcher (REQ-020) and the memory watchdog; it copies the result files back to `spike/perf/results/<lang>/<host-run>/` on nxt. Every measured run goes through this tool, on nxt too (`nxt` and `nxt-w8`). It holds a per-host lock, so that only one benchmark process runs per host at a time across all spike features (REQ-019), and it runs the cross-host hash check of the dataset as a pre-flight step before the first full run on a host (REQ-017).
- REQ-011: M7 (git) is measured on every host run, for all three ratios, at s1m with both shard widths and at s12m with 3-character shards, in a temporary repository under the data directory; copies are created one at a time and deleted after use. The git configuration is pinned and recorded: `core.fsmonitor=false`, `core.untrackedCache=false`, `feature.manyFiles=false`, `core.preloadIndex=true` (`false` in `nxt-w8`, where additionally `index.threads=8` and `pack.threads=8`), `gc.auto=0`, `maintenance.auto=false`, `commit.gpgsign=false`, no hooks, fixed `user.name` and `user.email`. Steps: initial `add` plus `commit`; `git status` on a clean tree; then, each starting from the clean initial commit (`git reset --hard`, followed outside the timed region by `git reflog expire --expire=now --all` and `git gc --prune=now` to restore the size baseline), the 1, 100 and 10 000 changes of the write list, each followed by `git status`, `git add -A` and `git commit` (timed separately); the size of `.git` after each step relative to the baseline; `git gc` time and resulting size at s1m. Warm cache; 3 repetitions, with a fresh repository per repetition at s1m; at s12m the initial commit is measured once and the steps are repeated after reset.
- REQ-012: Every measured value is written as a result record (REQ-016); `spike/perf/results/shared/RESULTS.md` reports the datasets (file counts, bytes, line counts per dataset and host), the environments, the cross-host hash check and M7 per host run, ratio and shard width, with a T7 verdict per host run, ratio and shard width.
- REQ-013: `spike/perf/sql/` holds the shared SQL definitions used unchanged by both language spikes: schema, indexes, the build procedure (PRAGMAs, transaction size, prepared inserts, index creation after the bulk insert), the M5 queries in SQL (`WITH RECURSIVE`), and the statements for M6c (reconcile a cache with changed shards), M6c-o (read all rows of a cache file into the object store) and M6w (update one row, read back one shard). For M6d the host language parses the JSONL and inserts through the prepared statements; SQLite JSON functions are not used. Every M6 result records `sqlite_version()`.
- REQ-014: The generator computes, with a simple single-threaded breadth-first search, the expected visited count for every start node and query, and writes it to `<dataset>/expected/visited.jsonl` (`start_id`, `query`, `visited`). Both language spikes check their M5 and M6 results against it.
- REQ-015: This feature creates the locked project skeletons that the language spikes fill with code: `spike/perf/generator/` (C#), `spike/perf/dotnet/` with System.IO.Hashing, Microsoft.Data.Sqlite, JsonSchema.Net and NJsonSchema and a `packages.lock.json`, and `spike/perf/python/` with orjson, xxhash, jsonschema, fastjsonschema, jsonschema-rs, watchdog and inotify_simple, locked for CPython 3.14.x and 3.14.xt on all hosts (binary-only installs). Whether one `uv.lock` can separate 3.14t from 3.14 is checked first; if not, two locked projects are used. A package without a 3.14t wheel (including transitive ones such as `rpds-py`) is excluded for 3.14t and listed in README.md, with the affected variants and measurements.
- REQ-016: Each result record is one JSON line with the fields `lang`, `variant`, `lib`, `host`, `host_run`, `measurement`, `metric`, `size`, `ratio`, `shard_chars`, `value`, `unit`, `run` (repetition index; the discarded warm-up is 0 and not written), `status`, `reason` (when not `ok`), `timestamp`, and a mandatory `params` object (at least: cache, threads, workers, fsync, kind, gc, parser, runtime settings, seed, limit_bytes, peak_pss_bytes, peak_rss_bytes, peak_hwm_bytes, machine_load, bench_commit, sqlite_version where applicable, override). `status` is `ok`, `stopped` (memory limit, watchdog or time cap), `skipped` (not run because of the stop policy), or `failed` (crash, correctness or fixture check failure). A JSON Schema for the record and a checker validate collected results.
- REQ-017: No measurement changes the shared datasets: every write (M3, M4b, M4c, M6c, M6c-o, M6w, M7) works on a per-run copy of the affected dataset or shards. The cross-host hash check runs before the first full run on each host (REQ-010) and again before the final report.
- REQ-018: Cap and stop policy: every repetition of every measurement is capped at 30 minutes; the warm-up does not count toward cap or stop. Sizes run in ascending order. After a repetition is stopped (cap, memory limit or watchdog), the remaining repetitions of that configuration and the larger sizes of the same configuration are not run and are recorded as `skipped` with the stop as reason. A configuration is the combination of `lang`, `variant`, `lib`, `measurement`, `ratio`, `shard_chars` and `host_run`.
- REQ-019: Only one benchmark process runs per host at a time, across all spike features (enforced by REQ-010); `nxt` and `nxt-w8` runs never overlap.
- REQ-020: A launcher in `spike/perf/scripts/` runs each repetition: it records a monotonic timestamp before starting the benchmark process, starts it in a new process with `oom_score_adj` 1000 (inherited by its children), attaches the watchdog, receives the benchmark's "ready" signal (the end of T1), enforces the time cap, applies the stop policy, and writes the `stopped`, `skipped` and `failed` records for processes that cannot write their own. The benchmark processes write their own `ok` records.

### Acceptance Criteria

- [x] ACC-001: `spike/perf/README.md` covers every item of REQ-001, and the owner has approved it before any measurement starts.
- [x] ACC-002: Two generator runs with the same parameters produce identical hashes for every file; all 24 datasets exist on every host; the cross-host hash check passes (REQ-007, REQ-017).
- [x] ACC-003: Start lists, write lists for every writing measurement, byte-identity sample lists, both schema copies, the invalid-line fixtures and `expected/visited.jsonl` exist and are documented in README.md.
- [x] ACC-004: `results/env/<host>.json`, captured after the project skeletons exist, shows identical pinned versions of .NET SDK, NuGet packages, uv, CPython 3.14.x, CPython 3.14.xt, Python packages and git on all three hosts, or a documented override (REQ-006), plus the SQLite version of each binding.
- [x] ACC-005: The memory watchdog works on every host: a test process tree that allocates without bound is stopped at the limit; a forked test tree with shared pages is measured by PSS without double counting; for a tree of 120 processes, the p95 of 100 polls is below 10 ms (measured maxima in Phase 130: nxt 9.4, jsys0 9.9, jsys1 8.7 ms; an orchestrator rerun on nxt reached a maximum of 10.56 ms at a p95 of 9.93 ms); a simulated low system memory triggers the system check; both stops are recorded with peaks and reason.
- [x] ACC-006: The remote run tool runs a trivial benchmark on nxt, jsys0 and jsys1 through the launcher and watchdog, with `GRAPHMGR_SPIKE_DATA` passed through, the per-host lock held and the pre-flight hash check run, and collects its result files on nxt.
- [x] ACC-007: M7 results exist for all four host runs, all three ratios, s1m with both shard widths and s12m with 3-character shards.
- [ ] ACC-008: `results/shared/RESULTS.md` contains the dataset table, the environment table, the hash check result and the M7 tables with a T7 verdict per host run, ratio and shard width, and the owner has reviewed it.
- [x] ACC-009: After `fdatasync` and eviction, the cached share of a dataset is below 1 % on every host (REQ-009).
- [x] ACC-010: Every line of the s10k and s100k datasets, and a seeded sample of 100 000 lines of every s1m and s12m dataset, is valid against its schema (both copies) with the reference validator `jsonschema`; every fixture line gets its expected verdict.
- [x] ACC-011: `spike/perf/sql/` exists and runs without errors against s10k in both Microsoft.Data.Sqlite and Python `sqlite3`; the M5 queries in SQL return the counts of `expected/visited.jsonl`.
- [x] ACC-012: Both project skeletons build or install on all three hosts with identical lock files; the 3.14t exclusions and the lock mechanism used are documented.
- [x] ACC-013: The result checker validates the records of the trivial benchmark (ACC-006) and of M7.
- [x] ACC-014: The intermediate pull request (Task 140.120) is merged into `dev`.
- [x] ACC-015: The launcher is shown to work: a benchmark killed by the watchdog and one exceeding the time cap each produce a `stopped` record; the following repetitions and larger sizes produce `skipped` records; a crashing benchmark produces a `failed` record; T1 is measured from before process start to the ready signal.
- [ ] ACC-016: The final pull request (Task 160.110) is merged into `dev`.

### Scope

#### Included

- README.md, `versions.json`, the shared SQL definitions, the result record schema and checker.
- Generator, schemas, fixtures, start lists, write lists, sample lists, reference visited counts; datasets on all hosts.
- Toolchain installation and locked project skeletons on nxt, jsys0 and jsys1; environment capture and version check.
- Run infrastructure: launcher, eviction, memory watchdog, remote run with per-host lock.
- The git benchmark M7 and the shared results report.

#### Explicitly Out Of Scope

- The language-specific measurements (FEAT feat-1-spike-cs, FEAT feat-2-spike-py).
- The comparison, the decisions and the DECs (FEAT feat-4-spike-cmp).
- Aligning library versions across languages (each language uses its own libraries, including SQLite).
- Embeddings, REST, MCP, storage providers and attachments.
- System-wide installation of any tool (no `sudo`, no system packages), cgroups and `ulimit` limits.
- Production code quality and reuse of spike code in the product.

### Dependencies

#### Depends On

- SSH access from nxt to jsys0 and jsys1 (available at planning time).

#### Blocks

- FEAT feat-1-spike-cs and FEAT feat-2-spike-py: start after the intermediate pull request of Task 140.120 is merged into `dev`.
- FEAT feat-4-spike-cmp: needs `results/shared/RESULTS.md` (final pull request, Task 160.110).

### Design Notes

**Hosts (at planning time, 2026-12-13):**

| Host | CPU | RAM | Data directory | Notes |
|---|---|---|---|---|
| nxt | Intel Core Ultra 9 285HX, 24 threads | 122 GiB | `~/graphmgr-spike-data` (ext4) | owner's workstation, shared with other work |
| jsys0 | Intel Xeon w9-3595X, 120 threads | 502 GiB | `~/graphmgr-spike-data` (ext4 on RAID) | 12 users; git 2.34 installed, 2.53 to be built |
| jsys1 | AMD EPYC 9565, 72 threads | 235 GiB | `/work/graphmgr-spike-data` (ext4, separate 100 GB virtual disk, `noatime`) | VM; root disk has only about 12 GB free |

**Host runs.** Each host run gets its own threshold verdicts and is its own deployment class for the recommendations of FEAT feat-4-spike-cmp:

- `nxt`: all cores.
- `nxt-w8`: on nxt, every parallel step limited to 8 workers (thread pools, process pools, .NET effective processor count and server-GC heaps without CPU affinity, git threads). The process is not pinned to CPUs.
- `jsys0`: all cores.
- `jsys1`: all cores.

**Measurement catalogue (exact definitions go into README.md):**

| Id | Measurement | Shard widths | Feature |
|---|---|---|---|
| M1 | Load: read, parse and index all shards; cold and warm cache; single-threaded and parallel; parse time and index time separately (wall times of the phases) | both | feat-1, feat-2 |
| M1b | JSON Schema validation of all loaded entities, per library, separately from M1; in parallel variants per shard in the parsing workers, in single-threaded variants serially; schema preparation time (once per process or worker) reported separately | both | feat-1, feat-2 |
| M2 | Memory after load (`VmRSS` after a full GC; for C# also the managed heap; for multi-process variants the PSS peak of the tree) | both | feat-1, feat-2 |
| M3 | Single write: change one entity from the write list, rewrite its shard via temporary file and rename; with and without fsync; nodes and edges; p50/p95/p99; s1m and s12m | both | feat-1, feat-2 |
| M4 | Change detection, in two parts: (s) stat sweep over the known shard file list and XXH3-64 of one median shard, single-threaded; (h) full hash sweep, parallel; s1m and s12m | both | feat-1, feat-2 |
| M4b | Reload one shard: parse a changed shard, remove its old entities and adjacency from memory and indexes, insert the new ones; p50/p95/p99 | both | feat-1, feat-2 |
| M4c | Watcher latency with an inotify-based watcher per language library: write a shard, time until the watcher reports it and until the M4b reload is done; s1m and s12m | both | feat-1, feat-2 |
| M5 | Traversal in memory: neighbours; 2-hop and 3-hop over `from`, `to`, `cc` ignoring direction; p50/p95/p99 and visited count | 3 only | feat-1, feat-2 |
| M6 | SQLite `:memory:` and file, built from the loaded object store: build time, memory increase (RSS delta) or file size, M5 queries in SQL; the query times also stand for the SQLite-only model, whose database has the same content | 3 only | feat-1, feat-2 |
| M6d | SQLite-only model: load the JSONL files directly into SQLite without an object store (`:memory:` and file): load time and resident memory | both | feat-1, feat-2 |
| M6w | SQLite write path: update one row from the write list, read its shard back from SQLite, write the shard (temporary file and rename); p50/p95/p99 | both | feat-1, feat-2 |
| M6c | Reopen a SQLite cache: open an existing cache file, stat sweep, reparse and apply 1, 10 and 100 changed shards, until SQL queries work | both | feat-1, feat-2 |
| M6c-o | Objects from cache: read all rows of an existing cache file into the object store, stat sweep, reparse and apply 1, 10 and 100 changed shards, until in-memory queries work | both | feat-1, feat-2 |
| M7 | Git: initial commit, status, add and commit after 1/100/10 000 changes, repository size relative to baseline, gc | s1m both, s12m 3 | this feature |

All measurements run for every size, ratio and host run unless the table restricts them. Shard width "3 only" means the measurement does not depend on shard width (see REQ-001).

**Data model (summary; README.md is authoritative):**

- Node types: email, document, person, thread, tag, folder. Edge types: from, to, cc, in_thread, in_folder, tagged, has_attachment (email); in_folder, authored_by (document). Person popularity is skewed (power law), so some start persons are hubs. The ratio (1:3, 1:5, 1:10) is reached by varying edges per email (recipients, cc, tags); a size is a fixed total of entities, so s12m is 3M nodes and 9M edges at 1:3, 2M and 10M at 1:5, about 1.1M and 10.9M at 1:10.
- Node line: `id, type, schema_version, created, updated, name, description?, ref?, attrs`. Edge line: `id, type, src, dst, directed, schema_version, created, updated, attrs`. Keys in this fixed order; printable ASCII only; no floats; timestamps `yyyy-MM-ddTHH:mm:ss.fffZ`; ids as lowercase UUID strings.
- Ids are random UUIDv4 from the seeded generator; the shard is the first 2 or 3 hex characters; lines are sorted by id within a shard.
- Target line sizes: about 300 to 400 bytes per node, about 200 bytes per edge.

**Measurement protocol:** before each run, record the machine load; one discarded warm-up repetition; at least 5 repetitions (3 at s12m); every repetition in a new process through the launcher; report minimum, median and maximum of the repetitions; latency measurements report p50/p95/p99 over their operations. Cold-cache runs evict the data files first (REQ-009). One benchmark per host at a time (REQ-019). Cap and stop policy: REQ-018.

**Thresholds (confirmed by the owner on 2026-12-13); memory in GiB.** The D2 models are: (a) objects only, (b) hybrid (objects plus SQLite index), (c) SQLite only.

| Id | Metric | s1m | s12m | Judged on |
|---|---|---|---|---|
| T1 | Cold start until queries work | ≤ 10 s | ≤ 60 s | (a) M1 cold; (b) M1 cold + M6 build; (c) M6d cold; cache options M6c / M6c-o at 10 changed shards |
| T2 | Memory after load | ≤ 2 GiB | ≤ 16 GiB | (a) M2; (b) M2 + M6 memory increase; (c) M6d |
| T3 | Single write, p99, without fsync | ≤ 20 ms | ≤ 50 ms | (a) M3; (b) M3 + the row update of M6w; (c) M6w |
| T4 | Neighbour query, p99 | ≤ 1 ms | ≤ 5 ms | (a) M5; (b) the faster of M5 and M6 queries; (c) M6 queries |
| T5 | 2-hop query, p99 | ≤ 50 ms | ≤ 500 ms | as T4 |
| T6 | Change check before a read (stat sweep over all shards) | ≤ 2 ms | ≤ 2 ms | M4 part (s) |
| T7 | `git status` / `git add -A` plus `git commit` (sum) after 100 changes | ≤ 2 s / ≤ 10 s | ≤ 5 s / ≤ 30 s | M7; both parts must pass |

Rules: thresholds are decision criteria, not gates; a miss does not stop the spike, and the margin is reported. A verdict (pass, fail, stopped, skipped, not measured) is given per host run, ratio, shard width, variant and library, for s1m and s12m only; s10k and s100k show scaling and are not judged. The hybrid values (b) are sums of separately measured parts and are labelled as an approximation. T1 is judged without validation and reported a second time including M1b, per library, for information. Writes with fsync, 3-hop queries, M4b, M4c and the combined latency of a check plus a read have no threshold and are reported for information. How verdicts become recommendations is defined in FEAT feat-4-spike-cmp.

**Repository layout (spike code is throwaway):**

```
spike/perf/
  README.md               data spec, encoding, catalogue, protocol, host runs, format, thresholds
  versions.json           pinned versions and per-host overrides
  generator/              C# generator (locked project)
  dotnet/                 C# benchmark skeleton (locked); code by FEAT feat-1-spike-cs
  python/                 Python benchmark skeleton (locked); code by FEAT feat-2-spike-py
  sql/                    shared SQL definitions
  scripts/                launcher, evict, watchdog, remote run, env capture, git_bench, result checker
  results/schema.json     result record schema
  results/env/            <host>.json
  results/shared/         <host-run>/*.jsonl (M7), datasets and hash check, RESULTS.md
  results/csharp/         (FEAT feat-1-spike-cs)
  results/python/         (FEAT feat-2-spike-py)
<data dir>/<size>-<ratio>-<chars>/{nodes,edges}/<prefix>.jsonl, schemas/, fixtures/, start/, writes/, samples/, expected/
```

**Resources:** per host about 22 GB for the 24 datasets, plus one M7 repository copy at a time (up to about 8 GB), plus per-run copies for write measurements; free space at planning time: nxt about 190 GB, jsys0 about 1.2 TB, jsys1 `/work` about 98 GB.

**Risks:**

- Synthetic data may not match real mail data (mitigation: README documents the distribution; the generator is parameterized).
- Load from other users on jsys0 and other work on nxt adds noise (mitigation: record load, repeat, report spread).
- jsys1 is a VM: disk and fsync numbers reflect a virtual disk, and the hypervisor's page cache cannot be evicted from inside the VM, so its cold-cache numbers may be optimistic (recorded in `env`).
- Building git on jsys0 may fail without build dependencies (fallback: override entry with git 2.34, owner informed).
- The watchdog samples every 100 ms, so a fast allocation spike can exceed the limit briefly (mitigation: `oom_score_adj` 1000 makes the benchmark the kernel's first victim; `VmHWM` records the true per-process peak).
- Reading `smaps_rollup` for many processes costs time (checked in ACC-005).
- The expected runtime is long because M1b runs completely (owner decision S9); the worst case is estimated in README.md, and the cap and stop policy bounds it.

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; stays accepted; its driver "every node and edge its own file" gets a clarifying update in FEAT feat-4-spike-cmp.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; expected to be superseded (D3).
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; expected to be superseded by the D2/D5 and D6 DECs together, with carried-forward parts.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; expected to be superseded with carried-forward parts (D4).

### Task List

#### Phase 100: Preparation and Hosts

- [x] Task 100.100: Create branch `feat-3-spike-base` from `dev`.
- [x] Task 100.110: Choose the pinned versions (.NET 10 SDK, uv, CPython 3.14.x and 3.14.xt, git 2.53.x) and record them in `spike/perf/versions.json`.
- [x] Task 100.120: Install the .NET SDK and uv in the home directory on nxt, jsys0 and jsys1; install CPython 3.14.x and 3.14.xt with uv on all three.
- [x] Task 100.130: Provide git 2.53.x on all hosts: use the system git where it matches the pin, otherwise build from source in the home directory (expected on jsys0); if a build fails, add an override entry and inform the owner.
- [x] Task 100.140: Implement the environment capture and the version check with the override mechanism (REQ-006).
- [x] Task 100.150: Create the locked project skeletons (generator, C#, Python); check the 3.14t lock mechanism and wheel availability; check that they build or install on all hosts (REQ-015).
- [x] Task 100.160: Run the environment capture and version check on all hosts after the skeletons exist (ACC-004).

#### Phase 110: Specification

- [x] Task 110.100: Write `spike/perf/README.md` (REQ-001), including the result record format, metric vocabulary, naming scheme, expected-record matrix and runtime estimate.
- [x] Task 110.110: Owner review and approval of README.md; record it in Decisions Made.

#### Phase 120: Generator

- [x] Task 120.100: Implement the generator for all sizes, ratios and shard widths (REQ-002).
- [x] Task 120.110: Generate the start lists, write lists and byte-identity sample lists (REQ-003).
- [x] Task 120.120: Generate the schemas in both copies and the invalid-line fixtures (REQ-004).
- [x] Task 120.130: Check determinism, sorting, key order, canonical encoding, counts, ratios and line sizes at s10k and s100k.
- [x] Task 120.140: Check data validity against the schemas and the fixture verdicts with the reference validator (ACC-010). The seeded 100 000-line sample of every s1m and s12m dataset (`check_validity.py --sample 100000`) runs in Phase 140, after the datasets exist.
- [x] Task 120.150: Compute the reference visited counts (REQ-014).
- [x] Task 120.160: Write the shared SQL definitions and check them at s10k in both SQLite bindings (REQ-013, ACC-011).

#### Phase 130: Run Infrastructure

- [x] Task 130.100: Implement the page-cache eviction tool with `fdatasync` and the `mincore` check (REQ-009, ACC-009).
- [x] Task 130.110: Implement the memory watchdog with PSS sums and peak recording (REQ-008); test it on every host (ACC-005).
- [x] Task 130.120: Implement the remote run tool with the per-host lock and the pre-flight hash check (REQ-010, REQ-019); test on nxt, jsys0 and jsys1 (ACC-006).
- [x] Task 130.130: Implement the result record schema and checker (REQ-016, ACC-013).
- [x] Task 130.140: Implement the launcher with process-start timing, ready signal, `oom_score_adj`, time cap and stop policy (REQ-018, REQ-020); test it (ACC-015).

#### Phase 140: Datasets on All Hosts

- [x] Task 140.100: Generate all 24 datasets on nxt, jsys0 and jsys1 (REQ-007).
- [x] Task 140.105: After generating the datasets on the first host (before the other hosts), report a quick summary to the owner: generation time and dataset sizes compared with the estimates of `spike/perf/README.md` section 15 and Design Notes (Resources), with the resulting projection for the other hosts (README section 15 rule (c)).
- [x] Task 140.110: Run the cross-host hash check; record file counts, bytes and line counts.
- [x] Task 140.120: Owner review of Phases 100 to 140; open the intermediate pull request into `dev` and merge it after approval (ACC-014).

#### Phase 150: Git Benchmark (M7)

- [x] Task 150.100: Implement `scripts/git_bench` (REQ-011) and test it at s10k.
- [x] Task 150.105: Run Task 150.110 on the first host run first; then, before the remaining host runs, report a quick runtime summary to the owner: measured M7 wall time compared with the M7 estimate of `spike/perf/README.md` section 15 and the updated projection per host (README section 15 rule (c)).
- [x] Task 150.110: Run M7 on all four host runs: all ratios, s1m with both shard widths, s12m with 3-character shards.

#### Phase 160: Report

- [x] Task 160.100: Repeat the cross-host hash check (REQ-017); write `results/shared/RESULTS.md` (REQ-012).
- [ ] Task 160.110: Owner review of RESULTS.md; open the final pull request into `dev` and merge after approval (ACC-016). Runs after Phase 170 (Review Fixes), which was added after Task 160.100.

#### Phase 170: Review Fixes

- [x] Task 170.100: Launcher preparation failures (E1, I1): read `params.machine_load` at the start of every job, before preparation, eviction or pre-read; any preparation failure gives one `failed` record and the batch goes on; RESULTS.md notes the old timing of the committed M7 records.
- [x] Task 170.110: M2 records in the M1 `warm` job (E2): the launcher accepts `measurement` = `M2` only from M1 jobs with cache `warm`; `check_results.py` checks M2 records (cache `warm`, an M1 record of the same job and cell in the file); README 10 and 12.2.
- [x] Task 170.120: Write-list rules (E3, G1, I3): README 6.4, 9.4, 9.5 and 10 (M3 fsync series from a fresh run copy `<work_dir>/data-fsync/` and a fresh setup load; expected bytes after earlier writes of the job); the launcher creates the M3 fsync copy; `check_dataset.py` checks the lists applied in one process; datasets unchanged.
- [x] Task 170.130: Launcher contract details (G2, G3): README 9.6 preparation job contract with checkpoint before exit and 9.3 `t1` rule; the launcher rejects a prepared cache with a non-empty `-wal`; test stub `scripts/test_bench.py` and batch `batches/launcher-negative-test.json` (E1, E2, G2).
- [x] Task 170.140: Memory limit per job and near-limit rerun (D2, S1): the launcher computes the limit at job start; only `memory limit` stops are rerun; README 9.7.
- [x] Task 170.150: README discrepancies (D1, D3, D6): M7 as a pre-read measurement without a `cache` series (9.2); the generator's real stream keys (4.4); layout with `memwatch.py` and the new scripts (1).
- [x] Task 170.160: Shared constants (S2): new `scripts/common.py` (`HOST_OF_RUN`, `SEED`, `utc_now`, `batch_stamp`), imported by the other scripts; behaviour unchanged.
- [x] Task 170.170: Results checks and report (D4, I2): `make_results.py` takes the newest batch per configuration and size; `check_results.py` checks `params.runtime` keys per `lang` and `sqlite_version` on SQLite variants; RESULTS.md regenerated (one added limitation line, no number changed).
- [x] Task 170.180: Reproducible summary files (I4): new `scripts/dataset_stats.py` regenerates `datasets.json` and `hash-check-final.json`; `remote_run.py hashes --record FILE` writes the final hash check summary.
- [x] Task 170.190: Plan and agent notes (D5, D7, I5): ACC-005 reworded to the p95 of 100 polls; RESULTS.md authoritative for the three T7 values that are 1 ms off; AGENTS.md points to `spike/perf/README.md` and its section 16 change rule.
- [x] Task 170.200: Phase-end gate: lint, result checks, report check, watchdog test, launcher test batches, snapshot runs on all hosts, dataset checks, plan lint; update Progress.

## Progress

### Current Status

**As of 2026-12-13**: Phases 100 (Preparation and Hosts), 110 (Specification), 120 (Generator) and 130 (Run Infrastructure) and Tasks 140.100 to 140.110 are done. The pinned toolchains, locked skeletons and environment capture exist on all three hosts; `spike/perf/README.md` is approved, with the owner's changes of 2026-12-13 applied (ACC-001). The generator, schemas, fixtures, lists, reference visited counts and `spike/perf/sql/` exist and pass their checks (ACC-003, ACC-011 passed). The run infrastructure (eviction, memory watchdog, launcher, remote run tool with per-host lock and pre-flight hash check, result schema and checker) works on all three hosts (ACC-005, ACC-006, ACC-009, ACC-015 passed; ACC-013 passed for the trivial benchmark, the M7 part follows in Phase 150). All 24 datasets exist on nxt, jsys0 and jsys1 (95 146 files, 22 439 133 603 bytes, 79 064 570 lines per host), every dataset check passes on every host, and the cross-host hash check passes; the full hash files and `results/shared/datasets.json` are recorded (ACC-002, ACC-010 passed). The intermediate pull request PR #5 is merged into `dev` (Task 140.120; ACC-004, ACC-012, ACC-014 met). Phase 150 (Git Benchmark, M7) is done: `scripts/git_bench.py` and the M7 batch passed the s10k test (Task 150.100); the owner approved the size-delta interpretation, and README sections 10 and 12.2 were updated (Decisions Made, 2026-12-13 19:15); M7 ran at commit 90ea41b on all four host runs with 444 `ok` records each, complete against the section 13 matrix, and every T7 input passes (Tasks 150.105, 150.110; ACC-007, ACC-013 met). Task 160.100 is done: the repeated cross-host hash check passes (commit 0947cd1), and `spike/perf/results/shared/RESULTS.md`, generated by `scripts/make_results.py` from the committed results, contains the dataset, environment and hash check tables, the M7 tables and a T7 verdict per host run, ratio and shard width (36 of 36 pass). ACC-008 is only partly met and stays unticked: RESULTS.md exists, but the owner review is still open. ACC-011 is ticked on the Phase 120 evidence (`check_sql.py` and `spike-bench check-sql` passed at s10k in both bindings, the M5 SQL counts match `expected/visited.jsonl`; the check was re-run after commit 2f482ed). Phase 170 (Review Fixes) is done: every finding of the post-implementation review (E1 to I5) is fixed as the owner decided on 2026-12-13 (Decisions Made); ACC-005 now reads "p95 of 100 polls below 10 ms". All tasks except Task 160.110 are done. Waiting for the owner review of RESULTS.md (ACC-008) and the merge of the final pull request PR #6 into `dev` (Task 160.110, ACC-016); ACC-008, ACC-016 and Task 160.110 stay open until then.

### Blockers

- [x] Owner review of this plan.
- [x] The four approved plans are committed to `dev` (planning decision 2).

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 21:05:00.000+01:00 - Phase 170 done: review fixes E1 to I5

All findings of the post-implementation review (range d5bbe6f..3687231) are fixed (Tasks 170.100 to 170.200); the README changes are owner-approved and go to `dev` with PR #6 (README section 16). Datasets, hashes, `datasets.json`, `hash-check-final.json` and all committed result records are unchanged; M7 was not rerun.

- Code: `scripts/launcher.py` (E1, I1, E2, E3 copy, G2, D2, S1, S2, test option `--test-command`), `check_results.py` (E2, I2), `check_dataset.py` (I3), `make_results.py` (D4, I1 note), `remote_run.py` (S2, `hashes --record`), `memwatch.py` (docstring D2), `trivial_bench.py`, `git_bench.py`, `check_validity.py` (S2); new `common.py` (S2), `dataset_stats.py` (I4), `test_bench.py` and `batches/launcher-negative-test.json` (E1, E2, G2 tests). `spike/perf/README.md` sections 1, 4.4, 6.4, 9.1 to 9.7, 10, 12.1, 12.2. `AGENTS.md` Spike section (I5). `results/shared/RESULTS.md` regenerated: one added limitation line (I1), no number changed.
- E1: with the committed launcher, a missing dataset aborted the batch with `RuntimeError: launcher produced an invalid record: ... machine_load: None is not of type 'object'`; now the same batch writes 5 `failed` records (`prepare: dataset ... missing`) and the next configuration runs (10 `ok`).
- Negative test batch (local on nxt, scratch data directory, `--test-command scripts/test_bench.py`): 60 records, ok 45, failed 15, `check_results.py` 0 problems: missing dataset 5 `failed`; M1 `warm` with M2 records 20 `ok` (10 M1, 10 M2); M1 `cold` with M2 records 5 `failed` (`invalid records: measurement 'M2' != job 'M1'`); M6c with a checkpointed prepared cache 25 `ok` (cache with 4 891 shard rows); M6c whose preparation exits without checkpoint 5 `failed` (`prepare: prep-cache failed: cache.db-wal not empty (53592 bytes): no checkpoint before exit`). `check_results.py` on a negative file: 5 problems (M2 with cache `cold`, M2 without M1 record, `sqlite_version` null on `sqlite-file`, `sqlite_version` on `cpython-st`, wrong `runtime` keys).
- Launcher test batches (local, `--cap-seconds 3 --limit-bytes 268435456`, resp. `--simulate-low-after 0.5`): `m0-launcher-test` ok 40, failed 25, skipped 28, stopped 2; `m0-system-memory-test` stopped 1, skipped 9; identical to Phase 130; no rerun of the system memory stop (S1).
- `test_memwatch.py` on nxt: PASS (poll120 min / median / p95 / max 6.3 / 7.3 / 8.1 / 8.5 ms).
- S2 on the hosts: `remote_run.py run --batch batches/m0-trivial.json` with snapshot commit 512eb07 on `nxt`, `jsys0`, `jsys1`: version check pass, 20 `ok` each, `check_results.py` 0 problems; the snapshot results were deleted (not committed). An M7 s10k smoke batch (local, scratch) gave 54 `ok`.
- I3: `check_dataset.py` on the 12 s10k and s100k datasets on nxt: 12 of 12 pass (40 s); M3 overlaps reported as information: s10k 30 (r3, r5) and 78 (r10), s100k 2 (r3), 9 (r5), 7 (r10); M7 lists overlap as expected (each step starts from the reset).
- I4: `dataset_stats.py datasets --check` on nxt reads all 24 datasets (28 s) and reproduces `datasets.json` byte for byte; `dataset_stats.py final --check` reproduces `hash-check-final.json` byte for byte. `remote_run.py hashes --commit 512eb07 --record <scratch>`: PASS, 95 146 files, 0 problems, compute 6.5 / 5.7 / 7.1 s, hash files unchanged (SHA-256 `48554c9c...`).
- D4: `make_results.py --check` passes after regeneration; a synthetic partial rerun (one run of one configuration in a newer batch) now replaces the whole configuration and size.
- Gate: `uvx ruff check --line-length 120` and `uvx ruff format --check --line-length 120` on `spike/perf/scripts` pass; `check_results.py spike/perf/results/shared`: 10 files, 1 961 records, 0 problems. Cleanup: snapshot checkouts removed on all hosts (`remote_run.py clean`), scratch directories deleted.

#### 2026-12-13 20:21:00.000+01:00 - Task 160.100 done: hash check repeated, RESULTS.md written

Cross-host hash check repeated before the final report (REQ-017): `remote_run.py hashes --commit 0947cd1ba18061095c90a530710f0341a286e651` on 2026-12-13 19:16 UTC recomputed the XXH3-64 of every dataset file on nxt, jsys0 and jsys1 under each host's lock (6.7 / 5.8 / 7.2 s) and compared them: PASS, 3 hosts, 24 datasets, 95 146 files, 22 439 133 603 bytes, 0 problems. The rewritten `results/shared/hashes/<host>.json` are byte-identical to the committed Phase 140 files (SHA-256 `48554c9c...`, no diff). The result is recorded in the new file `results/shared/hash-check-final.json`. Afterwards the checkouts were removed on all hosts (`remote_run.py clean`).

New `spike/perf/scripts/make_results.py` (standard library only; `--check` exits 1 if the report is out of date) generates `spike/perf/results/shared/RESULTS.md` from `datasets.json`, `hash-check-final.json`, `results/env/<host>.json` and the M7 records (newest batch wins per cell, README 12.1). Sections: datasets (files, bytes, lines, shards, digest per dataset and host, totals, generation time and peak RSS); environments (CPU, RAM, OS, kernel, virtualization, mount and filesystem, pinned tools, NuGet and Python packages, lock file hashes, SQLite versions, overrides: none; M7 git settings per host run from the records); both hash checks; M7 per host run, ratio and shard width (initial steps and `baseline_bytes`; `status`, `add`, `commit` and `git_bytes_delta` for 1, 100 and 10 000 changes as min / median / max; `gc` and `gc_bytes` at s1m); T7 verdict per host run, ratio and shard width at s1m and s12m, on medians (add + commit as sum of medians, README 14), with margin as limit minus value and value divided by limit: 36 of 36 pass, largest value/limit 0.117 (`nxt-w8` s1m r10 c2, both parts; `nxt` s1m r10 c2, `add` + `commit`); the Task 150.105 runtime summary (batch span 0.40 to 0.56 h per host run against the 2.5 h estimate); limitations; sources (record files, `bench_commit` 90ea41b). No recommendations. Three T7 numbers were cross-checked by hand with `jq` against the jsonl records. Checks: `check_results.py spike/perf/results/shared` (10 files, 1 961 records, 0 problems); `uvx ruff check` and `uvx ruff format --check` with `--line-length 120` pass on `make_results.py`; `make_results.py --check` passes. Note: RESULTS.md computes the T7 values from the unrounded records; three values of the Phase 150 T7 table below differ by 1 ms through rounding (RESULTS.md: `nxt` s1m r10 c2 add + commit 1 169, not 1 170; `nxt` s1m r10 c3 add + commit 198, not 199; `nxt-w8` s1m r10 c2 status 233, not 234); RESULTS.md is authoritative.

#### 2026-12-13 20:15:00.000+01:00 - Phase 150 done: M7 on all four host runs (Tasks 150.105, 150.110)

All M7 runs used `remote_run.py run --host-run <host-run> --batch spike/perf/scripts/batches/m7-git.json --commit 90ea41bb496d195ca86f99e0c7c9707eb3d8bdf6` (commit 90ea41b, owner-approved size delta of README sections 10 and 12.2). Batches: `nxt` `20261213T180552Z-m7-git` (18:05 to 18:38 UTC), then in parallel (different hosts, each under its own lock) `jsys0` `20261213T183930Z-m7-git`, `jsys1` `20261213T183945Z-m7-git`, `nxt-w8` `20261213T183937Z-m7-git` (18:39 to 19:13 UTC). Pre-flight hash check: passed on jsys0 and jsys1 (recomputed there, other hosts reused), already passed on nxt; the hash files are unchanged. Each host run: 27 jobs, 444 records, all `ok`, exit code 0; every cell of the README section 13 M7 rows (s1m widths 2 and 3, s12m width 3, ratios 3, 5, 10, runs 1 to 3, every required metric and `changes` value) is present; one git configuration per host run (`nxt-w8`: `core.preloadIndex=false`, `index.threads=8`, `pack.threads=8`, `threads` 8; others `threads` = all CPUs), `bench_commit` 90ea41b, `cached_share` 1.0. `check_results.py spike/perf/results/shared`: 10 files, 1 961 records (ok 1 896, failed 25, skipped 37, stopped 3; the non-ok records are the Phase 130 M0 launcher tests), 0 problems. ACC-007 and ACC-013 met.

Task 150.105 (README section 15 rule (c)), reported to the owner after `nxt`, before the other host runs: measured job wall time for host run `nxt` 0.54 h (32 min with setup) against the estimate of about 2.5 h; per configuration: s1m 107 to 115 s (3 jobs of 35 to 38 s), s12m 412 to 418 s (run 1 248 to 252 s, runs 2 and 3 80 to 85 s); longest job 252 s against the 1 800 s cap. Projection then: `nxt-w8` 35 to 45 min, `jsys0` and `jsys1` 30 to 45 min each; host totals of section 15 change by less than 2 % (nxt about 196 h, jsys0 and jsys1 about 98 h). Measured afterwards (job wall time): `nxt-w8` 0.55 h, `jsys0` 0.45 h, `jsys1` 0.40 h.

T7 inputs (median of 3 runs, 100 changes; `status` ms / `add` + `commit` ms; all pass against 2 s / 10 s at s1m and 5 s / 30 s at s12m):

| Host run | s1m r3 c2 | s1m r5 c2 | s1m r10 c2 | s1m r3 c3 | s1m r5 c3 | s1m r10 c3 | s12m r3 c3 | s12m r5 c3 | s12m r10 c3 |
|---|---|---|---|---|---|---|---|---|---|
| nxt | 202 / 1 015 | 214 / 1 089 | 227 / 1 170 | 34 / 175 | 36 / 179 | 38 / 199 | 176 / 833 | 194 / 926 | 206 / 1 030 |
| nxt-w8 | 209 / 1 015 | 220 / 1 096 | 234 / 1 175 | 49 / 195 | 48 / 212 | 49 / 200 | 179 / 839 | 197 / 937 | 216 / 1 030 |
| jsys0 | 145 / 793 | 155 / 852 | 165 / 939 | 23 / 107 | 26 / 114 | 25 / 120 | 118 / 655 | 133 / 726 | 155 / 817 |
| jsys1 | 102 / 609 | 110 / 661 | 117 / 701 | 14 / 73 | 14 / 77 | 16 / 85 | 83 / 490 | 92 / 547 | 104 / 620 |

On nxt, other values: 2-character shards cost about 6 times the 3-character time for 100 changes at s1m; 10 000 changes take `add` 3.7 to 4.4 s and `status` 0.6 to 0.7 s at s1m, `add` 38 to 41 s and `status` 6.1 to 6.5 s at s12m; initial `add` 4.2 to 5.2 s (s1m) and 51 to 56 s (s12m); `.git` 95 to 104 MB (s1m) and 1.15 to 1.19 GB (s12m) after the initial commit; `gc` at s1m 11.3 to 13.1 s. Result files (new, for commit): `spike/perf/results/shared/{nxt,nxt-w8,jsys0,jsys1}/<batch>-m7-git.jsonl`; job logs stay local. Cleanup: `m7/` copies and remote run directories are gone on all hosts, checkouts removed (`remote_run.py clean`); each data directory holds 22 GB (datasets, caches, environments); free: nxt 159 GB, jsys0 1.2 TB, jsys1 `/work` 77 GB.

#### 2026-12-13 19:05:00.000+01:00 - Task 140.120 closed; Task 150.100 done: git_bench and M7 batch, tested at s10k

Task 140.120 and ACC-014: the owner merged the intermediate pull request PR #5 into `dev` (squash commit dbb6c02, 2026-12-13). ACC-004 and ACC-012 were checked against the Phase 100 evidence and are met: `results/env/{nxt,jsys0,jsys1}.json` (captured after the skeletons) show `version_check` pass, identical SDK 10.0.405 and runtime 10.0.16, uv 0.13.15, CPython 3.14.11 and 3.14.11t, git 2.53.0, identical NuGet and Python package versions, no overrides, and the SQLite versions of each binding (3.54.0, 3.55.0); the lock files have identical SHA-256 on all hosts (generator `a29c6aa8...`, dotnet `baa220bc...`, `uv.lock` `60850be0...`); the skeletons built and installed on all three hosts (Phase 100, and again with every checkout of Phases 130 and 140); README section 3 documents the lock mechanism and the 3.14t exclusion.

Task 150.100: new `spike/perf/scripts/git_bench.py` (README 10, REQ-011, standard library only) and the batch files `scripts/batches/m7-git.json` (all three ratios; s1m at width 2, s1m and s12m at width 3) and `m7-s10k-test.json`. `launcher.py`: M7 jobs get runs 1 to 3 at every size (no warm-up, as before), are pre-read as warm by definition (`cached_share` recorded, `cache` null), `params.changes` is accepted as an in-process series for M7, and `$GRAPHMGR_SPIKE_DATA/m7/` is deleted after every M7 configuration. Tests (snapshot commits, results not kept): `remote_run.py run --batch batches/m7-s10k-test.json --snapshot` on `nxt` and `nxt-w8`: 18 jobs and 324 `ok` records each, `check_results.py` 0 problems, `nxt-w8` records carry `core.preloadIndex=false`, `index.threads=8`, `pack.threads=8` and `threads` 8; the s12m reuse path, tested with a scratch dataset root that labels s10k-r5-c3 as s1m and s12m: 94 `ok` records (s12m run 1 with initial metrics, runs 2 and 3 change steps only, no `gc` at s12m); with `--cap-seconds 1`: 1 `stopped` and 5 `skipped` records; `m7/` was empty after every batch. Lint: `uvx ruff check --line-length 120` and `uvx ruff format --check --line-length 120` pass. Probe at s1m-r5-c3 (nxt, scratch): `.git` 101.7 MB after the initial commit (loose objects), 91.6 MB after the first `gc --prune=now`; initial `add` 5.0 s, `gc` 11.2 s.

#### 2026-12-13 16:36:00.000+01:00 - Phase 140 Tasks 140.100, 140.105, 140.110 done: datasets on all hosts, cross-host hash check

Task 140.100: all 24 datasets generated into the data directory root (README section 2) on nxt, jsys0 and jsys1 with `remote_run.py exec --commit 2f482ed` (checkout of the committed code, per-host lock held), one `spike-generator generate --size/--ratio/--chars` process per dataset in ascending size order, timed with `/usr/bin/time`. Generation wall time for all 24: nxt 261 s, jsys0 169 s, jsys1 184 s; per dataset at s12m 36.8 to 40.0 s (nxt), 24.0 to 25.0 s (jsys0), 23.6 to 30.1 s (jsys1); peak RSS 1.4 to 2.0 GiB at s12m, below 0.25 GiB up to s1m. Per host: 95 146 files, 22 439 133 603 bytes (22.4 GB, about 22 GB on disk), 79 064 570 lines; bytes and lines read from disk equal `manifest.json` for every file of every dataset on every host. Free space afterwards: nxt 161 GB, jsys0 1.2 TB, jsys1 `/work` 77 GB (root disk untouched).

Task 140.105 (README section 15 rule (c)): reported to the owner after nxt, before the other hosts: 261 s against the projected about 5 minutes, 22.4 GB against the estimated about 22 GB (Design Notes, Resources); dataset generation is not part of the section 15 host-run tables, so their projections (nxt about 200 h, jsys0 and jsys1 about 100 h each) are unchanged; projection for jsys0 and jsys1 of 5 to 8 minutes each, met (169 s and 184 s).

Checks on every host (all pass, wall times nxt / jsys0 / jsys1): `check_dataset.py` on the 12 s10k and s100k datasets (33 / 21 / 18 s); `check_validity.py` with every line on the 12 s10k and s100k datasets (71 / 62 / 45 s; 32 fixture cases each, both schema copies, `jsonschema` 4.26.0, 0 errors); `check_validity.py --sample 100000` on the 6 s1m and 6 s12m datasets (183 / 119 / 87 s; 0 errors; ACC-010); `check_dataset.py` on the 6 s1m datasets (235 / 170 / 146 s, peak 1.4 GiB) and, one dataset at a time, on the 6 s12m datasets (506 to 597 s / 357 to 379 s / 308 to 370 s per dataset, about 55 / 37 / 33 min in total, peak 14.2 to 16.2 GiB; each includes the width check against the other width).

Task 140.110: `remote_run.py hashes --commit 2f482ed` recomputed the XXH3-64 of every dataset file on each host under its lock (8.3 / 5.7 / 6.9 s) and compared them: PASS, 3 hosts, 24 datasets, 95 146 files, 0 problems; the three hash files are byte-identical (SHA-256 `48554c9c...`). With the two generator runs at s10k and s100k of Phase 120, ACC-002 is met: s1m and s12m were generated by three independent runs with identical hashes. New result files: `spike/perf/results/shared/hashes/{nxt,jsys0,jsys1}.json` (README 6.7, 4 797 697 bytes each) and `spike/perf/results/shared/datasets.json` (21.8 KB: per dataset and host the file count, bytes, line count, shard counts, shard bytes and lines, a dataset digest, generation wall time, peak RSS and disk use; the hash check verdict; totals per host), for `RESULTS.md` in Phase 160. `check_results.py spike/perf/results/shared` still passes (6 files, 185 records, 0 problems). No code changed. Cleanup: the old test datasets `p120/` on nxt, the Phase 100 `scratch/` on jsys0 and jsys1, all checkouts (`remote_run.py clean`) and the temporary files were removed; each data directory holds the 24 datasets (22 GB), `cache/`, `venv/`, `tmp/`, `bench.lock` and an empty `repo.git`. Also restored the heading of the Phase 120 Updates entry, which an earlier edit had merged into the end of the Phase 130 entry (text otherwise unchanged).

#### 2026-12-13 15:13:00.000+01:00 - README changes approved by the owner applied; generator and checks adapted

`spike/perf/README.md`: section 6.3 uses `k' = min(k, len(L))`, so no start list repeats an id; section 4.5 gives the line-size means measured at s100k (email ~387, document ~380, person ~293, thread ~257, tag ~211, folder ~217, edge ~272 bytes); the section 8 table lists the reconcile statements under M6c only (M6c-o only reads the cache; `select_shards.sql` serves both stat sweeps); section 9.7 describes the watchdog sampling as `memwatch.py` implements it (unchanged code). `sql/README.md` agrees with section 8. The generator applies the new start-list rule and fails on a duplicate id. `check_dataset.py` recomputes the start lists with the new rule, fails on a duplicate id, and checks line sizes against the new means (+-15 %). Gate: generator rebuilt in locked mode, 0 warnings; all 12 s10k and s100k datasets generated twice with identical SHA-256 for all 42 358 files. Compared with Phase 120, only 20 files changed, all in the s10k datasets: `start/hop2.txt` (6), `start/neighbours.txt` (r10, 2), `expected/visited.jsonl` (6) and `manifest.json` (6); shards and s100k files are unchanged. `check_dataset.py` (12 of 12, width check included), `check_validity.py` (12 of 12), `check_sql.py` and `spike-bench check-sql` (6 of 6 each) pass. Start-list lengths at s10k (neighbours/hop2/hop3, all distinct): r3 1008/375/108, r5 1004/249/107, r10 909/136/105. The test data in `~/graphmgr-spike-data/p120/run1` was replaced.

#### 2026-12-13 14:52:00.000+01:00 - Phase 130 done: eviction, watchdog, launcher, remote run, result checker

New in `spike/perf/scripts/` (stdlib Python, run with the pinned CPython 3.14.11 GIL environment; `hash_check.py` and `check_results.py` use the locked `xxhash` and `jsonschema`): `evict.py` (Task 130.100), `memwatch.py` and `test_memwatch.py` (Task 130.110), `remote_run.py` and `hash_check.py` (Task 130.120), `check_results.py` and `spike/perf/results/schema.json` (Task 130.130), `launcher.py`, `trivial_bench.py` (M0) and the test batches `batches/m0-trivial.json`, `m0-launcher-test.json`, `m0-system-memory-test.json` (Task 130.140). `spike/perf/README.md` unchanged.

- ACC-009: `evict.py --preread` on s100k-r5-c3 (8 123 files, 28 MB) and s10k-r5-c3: cached share 1.0 before and 0.0 after eviction on nxt, jsys0 and jsys1 (eviction 0.3 to 0.6 s). On jsys1 (VM) a cold M0 read of the 4 891 s10k shards takes about 7.0 s against 0.15 to 0.36 s on the other hosts, so the eviction does reach the virtual disk there (the hypervisor cache does not make it optimistic in this test).
- ACC-005 (`test_memwatch.py`, every host, all PASS): unbounded allocation stopped at a 256 MiB limit (PSS peak 273 to 308 MB); forked tree of 5 processes sharing 256 MiB: PSS sum 263 to 267 MiB, RSS sum 1 310 to 1 327 MiB, a 512 MiB limit does not fire; one full poll over 120 processes: median / p95 / max 6.6 / 8.2 / 9.4 ms (nxt), 7.7 / 8.9 / 9.9 ms (jsys0), 7.1 / 8.0 / 8.7 ms (jsys1); simulated low system memory stops the tree; both stops reported with limit, PSS, RSS and VmHWM peaks and reason; plus a cost-control test with a 1 GiB process (see Decisions Made).
- ACC-015 (via the remote run tool on nxt, `--cap-seconds 3 --limit-bytes 268435456`, resp. `--simulate-low-after 0.5`): watchdog kill and time cap each give one `stopped` record, the following runs and the larger size give `skipped` records (`stop policy: nxt/M0/s10k/run 1: ...`); crash (exit code 1 and SIGABRT), missing ready signal and a benchmark-detected failure (exit 3) give `failed` records and do not trigger skips; a stopped warm-up writes nothing; a near-limit memory stop was rerun once (development run). T1: the launcher records `t0` before `Popen`; the trivial benchmark's `t1` equals the ready line minus `GRAPHMGR_SPIKE_T0_NS` (cross-checked by the launcher) and is about 40 ms longer than the benchmark's own interpreter-start-to-ready time, so it includes process start.
- ACC-006: `remote_run.py run --batch batches/m0-trivial.json` for `nxt`, `nxt-w8`, `jsys0`, `jsys1` (s10k-r5-c3, cold and warm, 20 `ok` records each): commit shipped without GitHub, `GRAPHMGR_SPIKE_DATA` passed, version check passed, lock held (a concurrent `exec --lock-wait 0` got exit 75; an `nxt-w8` run waited for the `nxt` batch), pre-flight hash check run and passed on the first run of each host (s10k datasets plus s100k-r5-c3 generated on all three hosts: 7 datasets, 24 624 files, identical XXH3-64; a changed byte and a doctored hash file both fail the check and block the batch), results collected on nxt.
- ACC-013 (trivial benchmark part): `check_results.py spike/perf/results/shared`: 6 files, 185 records, 0 problems; a negative file with 8 broken records gives 17 problems (unit, null value, key order, vocabulary, host, missing key, run at s12m, duplicate cell).

Result files committed under `spike/perf/results/shared/<host-run>/` (M0, not in the matrix, about 150 KB); job logs (`logs/`, `*.log`) stay local (ignored by `.gitignore`). Scratch datasets and test checkouts were removed from all hosts; each data directory keeps `bench.lock` and an empty `repo.git`.

#### 2026-12-13 14:18:00.000+01:00 - Phase 120 done: generator, schemas, lists, visited counts, shared SQL

Generator `spike/perf/generator/` (`spike-generator generate --data <dir> --size/--ratio/--chars | --all`, README section 7): builds with the pinned SDK in locked mode, 0 warnings, no packages. It writes every file of README section 6 into `<dataset>.partial/` and renames it when complete. Determinism: all 12 s10k and s100k datasets (3 ratios, 2 widths; 42 358 files) generated twice, and again after a clean rebuild, plus once through `--all` (model shared by both widths): SHA-256 of every file identical in all runs. Checks (new, in `spike/perf/scripts/`, run with the pinned CPython 3.14.11 environment): `check_dataset.py` (Task 120.130: file set, manifest, ASCII and line endings, canonical encoding and key order of every line, ids, sharding and sorting, counts per type against the formula and `counts.json`, edge rules, line sizes, start lists and BFS visited counts recomputed independently, write lists, samples, fixture format, identical content of both widths) passes for all 12 datasets; `check_validity.py` (ACC-010, `jsonschema` 4.26.0, both schema copies, every line; schema keyword and portable-regex audit; 32 fixture cases with 14 valid controls) passes for all 12; its seeded sample mode was tested at s100k, s1m and s12m. `spike/perf/sql/` (README.md with the build procedure, 18 SQL files; hop queries with `WITH RECURSIVE`, no JSON functions) passes `check_sql.py` (Python `sqlite3` 3.55.0, also on 3.14.11t) and `spike-bench check-sql` (Microsoft.Data.Sqlite 3.54.0; new file `dotnet/SqlCheck.cs`, no package or project change) for all 6 s10k datasets: build of `:memory:` and file databases, row counts, every visited count of `expected/visited.jsonl` in both databases, all rows serialized back byte-identical, 500 M6w updates read back byte-identical, M6c reconcile with 10 changed shards. Measured on nxt: line bytes (mean) email about 387, document 380, person 293, thread 257, tag 211, folder 217, edges 272; s100k about 1 s per dataset and 75 MiB; s1m about 4 s and 195 MiB, 0.28 to 0.29 GB; s12m (one throwaway run each of r3 and r10 at width 3, deleted afterwards) about 37 s and 1.6 GiB peak, 3.35 to 3.49 GB, 100 000-line sample valid. Projection for Task 140.105: all 24 datasets in about 5 minutes per host (nxt), about 22 GB.

#### 2026-12-13 13:50:00.000+01:00 - Phase 110 done: README.md approved, quick runtime summaries added

Task 110.110 done: the owner approved `spike/perf/README.md` with the Phase 110 detail decisions, accepted the Phase 100 choices and kept S9 (see Decisions Made). For the new owner request, README section 15 got a rule for quick runtime summaries after the first runs (binding for this feature and for FEAT feat-1-spike-cs and FEAT feat-2-spike-py), and this plan got Task 140.105 (summary after the dataset generation on the first host) and Task 150.105 (summary after the first M7 host run). Next: Phase 120.

#### 2026-12-13 13:40:00.000+01:00 - Task 110.100 done: spike/perf/README.md written

`spike/perf/README.md` written (16 sections): overview and layout; hosts, host runs, data directory layout and per-host lock; toolchains, packages and the 3.14t exclusion (orjson only, so `cpython-ft-st` and `cpython-ft-tp` use stdlib `json` and `cpython-st-json` is needed); data specification (sizes, ratios, dataset naming `<size>-r<ratio>-c<chars>`, type shares, fixed and variable edges, Zipf degree distribution, seed and PRNG streams, ids, timestamps, line format and `attrs` per type, sharding and sorting); canonical encoding; dataset directory contents with file formats (schemas in both copies, invalid-line fixtures, start lists, write lists for every writing measurement, byte-identity sample list, `expected/visited.jsonl`, `expected/counts.json`, `manifest.json`); generator and shared SQL contracts; measurement protocol and launcher contract (process model, cache states, batch file, job file, ready signal over an inherited pipe fd, exit codes, correctness checks, hard-link run copies, prepared SQLite caches, cap and stop policy); exact measurement catalogue M1 to M7; runtime settings; result record format with `params`, metric vocabulary and naming scheme; expected-record matrix; thresholds with the exact records each judges (table and rules identical to this plan); runtime estimate (expected about 17 h C# and 75 to 80 h Python per host run, worst case of M1b about 50 h and 130 h); change rule. No Phase 100 file was changed. Waiting for owner review (Task 110.110).

#### 2026-12-13 13:24:00.000+01:00 - Phase 100 done: toolchains, skeletons, environment capture

Pins in `spike/perf/versions.json`: .NET SDK 10.0.405 (runtime 10.0.16), uv 0.13.15, CPython 3.14.11 and 3.14.11t, git 2.53.0. `scripts/install_toolchain.sh` installed uv into `~/.graphmgr-spike/uv/0.13.15/`, both CPythons into `~/.graphmgr-spike/python/` and the SDK into `~/.dotnet` (dotnet-install.sh) on all three hosts; `scripts/spike_env.sh` sets PATH, `GRAPHMGR_SPIKE_HOST`, `GRAPHMGR_SPIKE_DATA` and puts the NuGet and uv caches, the Python environments and `TMPDIR` under the data directory on every host. git: system 2.53.0 on nxt and jsys1; built from source on jsys0 into `~/.graphmgr-spike/git/2.53.0/` (with a static zlib 1.4, no curl, expat, OpenSSL or gettext), so no override is needed. Skeletons: `spike/perf/generator/` and `spike/perf/dotnet/` (System.IO.Hashing 10.0.16, Microsoft.Data.Sqlite 10.0.16, JsonSchema.Net 9.7.2, NJsonSchema 11.6.2, `packages.lock.json`, `global.json` without roll-forward, `nuget.config` with nuget.org only) and `spike/perf/python/` (one `uv.lock`, binary-only). `scripts/setup_skeletons.sh` restored in locked mode, built and installed on all three hosts; lock file SHA-256 identical on all hosts (generator `a29c6aa8...`, dotnet `baa220bc...`, `uv.lock` `60850be0...`). `scripts/env_capture.py` wrote `results/env/{nxt,jsys0,jsys1}.json`; version check passes on all three; `--compare` passes. SQLite versions recorded: Microsoft.Data.Sqlite 3.54.0, Python `sqlite3` 3.55.0 (both builds), identical on all hosts.

#### 2026-12-13 12:54:00.000+01:00 - Revised after second refinement review

Applied the owner decisions S1 to S10 and the mechanical findings of the second refinement review: watcher packages and M4c definition; SQLite versions recorded, not aligned; three D2 models with hybrid threshold sums; M6c-o and T1 for cache options at 10 changed shards; PSS-based watchdog; data-only eviction with `fdatasync`; launcher (REQ-020) with process-start timing, `oom_score_adj`, time cap for every measurement and `stopped`/`skipped`/`failed` records; extended write lists with exact changes and sample lists; completed canonical encoding and portable regex subset; M7 git configuration (`gc.auto=0` and others), size baseline and repetition design; verdict key with shard width; T7 both parts; machine load and benchmark commit in the record; environment capture after the skeletons; pre-flight hash check; final pull request criterion; minimum, median and maximum of the repetitions.

#### 2026-12-13 12:29:00.000+01:00 - Revised after refinement review

Applied the owner decisions R1 to R8 and the mechanical findings of the first refinement review.

#### 2026-12-13 11:58:00.000+01:00 - Created

Plan drafted from the 2026-12-13 design discussion and planning session (decisions 1 to 8). GitHub issue #3 created.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-13 21:05:00.000+01:00 - Owner decisions on the review findings; Phase 170 implementation decisions

The owner decided on 2026-12-13 (relayed by the orchestrator): (1) a new phase (Phase 170) fixes all findings E1 to I5 of the post-implementation review; the README changes this requires are approved and ship to `dev` with the final PR #6 (README section 16); (2) E3 is fixed by a README rule, without regenerating the datasets: in README 6.4 and 10 (M3) the fsync series starts from a fresh run copy and a fresh setup load, so both lists apply to the original bytes; datasets, hashes and `datasets.json` stay unchanged; (3) ACC-005 reads "p95 of 100 polls below 10 ms", with the measured maxima recorded (nxt 9.4, jsys0 9.9, jsys1 8.7 ms in Phase 130; an orchestrator rerun on nxt reached a 10.56 ms maximum at a p95 of 9.93 ms); `test_memwatch.py` stays as it is; (4) the Phase 160 Updates entry stays unchanged: RESULTS.md is authoritative for the three T7 values that differ by 1 ms from the Phase 150 table (`nxt` s1m r10 c2 add + commit 1 169, `nxt` s1m r10 c3 add + commit 198, `nxt-w8` s1m r10 c2 status 233).

Implementation decisions:

- E3: the launcher, not the benchmark, creates the second M3 run copy `<work_dir>/data-fsync/` (hard links, README 9.5), so no benchmark creates run copies; the job file is unchanged.
- E1: the launcher treats every `PrepError`, `OSError`, `RuntimeError`, `ValueError` and `KeyError` of the preparation as a failed job (one record); machine load and `cached_share` are reset at the start of each job.
- D2: the limit is computed after the preparation and immediately before T0 (`MemAvailable` minus 5 % of `MemTotal`); `--limit-bytes` still fixes it for tests; `near_limit` compares against the job's own limit.
- G2: a prepared cache is rejected when `cache.db-wal` exists and is not empty; the cache, `-wal` and `-shm` are deleted, the measured job is `failed`, and the next job of the dataset tries again.
- E2, I2 in `check_results.py`: an M2 record needs `params.cache` `warm` and an M1 `warm` record with the same `job_id` and cell in the same file; `params.runtime`, where not null, must have exactly the README 11 keys of its `lang` (M0 uses the Python keys); `sqlite_version` must be set on `ok` records of `sqlite-mem` and `sqlite-file` and null on all other variants.
- I3: the lists applied in one process are derived as segments that each start from original bytes: M3 two segments; M4b, M4c, M6w and each M6c list one segment each (one job per list); M7 three segments (reset to the initial commit). No two lists share a segment today, so the enforced rule has no pair yet; overlaps across segments are printed.
- I4: `dataset_stats.py` reads the stats on the local host and applies them to every host with the same digest; host-only fields (`gen_wall_s`, `gen_peak_rss_bytes`, `disk_bytes`) and run metadata (comment, generator commit, `tool`, `time`, `commit`, `compute_s`) are kept from the committed files. `remote_run.py hashes --record FILE` writes a new final summary with its own run metadata.
- S2: `common.py` (standard library only), not `check_results.py`, so that the standard-library scripts (`remote_run.py`, `git_bench.py`, `trivial_bench.py`) do not import `jsonschema`; `# isort: split` keeps the import order stable whether ruff runs from the repository root or from `scripts/`.
- Tests: launcher test option `--test-command` and the stub `test_bench.py` (never for measured runs); the stub's prep-cache skips the checkpoint at `shard_chars` 2.

#### 2026-12-13 20:15:00.000+01:00 - Phase 150 run decisions

The orchestrator decided on 2026-12-13, after the Task 150.105 summary had been relayed to the owner: the remaining host runs `jsys0`, `jsys1` and `nxt-w8` start together, because they run on different hosts, each under its own per-host lock (REQ-019 holds: `nxt` and `nxt-w8` did not overlap). The measured M7 runs use commit 90ea41b, not a snapshot.

#### 2026-12-13 19:15:00.000+01:00 - Owner decision: M7 size delta relative to the restored state

The owner approved on 2026-12-13 (relayed by the orchestrator) item 1 of the entry "Task 150.100 decisions": `git_bytes_delta` is the `.git` size after the step's commit minus the size right after that step's restore (reset, reflog expire, gc), measured before the changes are applied; `baseline_bytes` stays the size after the initial commit. `spike/perf/README.md` section 10 (M7 procedure) and the `git_bytes_delta` row of section 12.2 were changed accordingly (owner-approved change, goes to `dev` with the final pull request, README section 16); no metric was added, so section 13 and `results/schema.json` are unchanged. Items 2 to 6 of that entry stay pending the final review.

#### 2026-12-13 19:05:00.000+01:00 - Task 150.100 decisions: git_bench details (pending owner review)

Implementation details within README section 10; item 1 needs the owner's approval because it interprets the README text:

1. Size baseline: the README restores the baseline with `git gc --prune=now` before every change step, but the first gc packs the loose objects of the initial commit (s1m-r5-c3: 101.7 MB to 91.6 MB), so a delta relative to the size "after the initial commit" would be negative (about -10 MB at 1 change). `git_bytes_delta` is therefore the `.git` size after the commit minus the size of the restored state (after reset, reflog expire and gc, measured before the changes are applied); `baseline_bytes` stays the size right after the initial commit. Proposed README text for section 10 and 12.2: "`git_bytes_delta`: `.git` size after the commit minus the size after the restore (reset, reflog expire, gc) of that step".
2. Isolation: git runs with `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null` and `LC_ALL=C`; the repository is created with `git init --template= --initial-branch=main`, so no hooks (not even samples) exist; the pinned keys are set with `git config --local`, read back and recorded in `params.runtime.git_config` (only the keys that are set; `index.threads` and `pack.threads` only in `nxt-w8`).
3. Commands: `git commit --quiet --no-verify -m <msg>` (no summary diffstat, which at the initial commit would read every blob again); `git status` in the default format with output to `/dev/null`. Each step is timed with `CLOCK_MONOTONIC` around the git process (start to exit).
4. Restore: after reset, reflog expire and gc, also untimed `git update-index -q --refresh`, so the racily clean index entries left by `reset --hard` do not make the next timed `git status` hash files. Changes are applied per shard in one temporary file and rename (all entries of a shard at once), with the `old` check of README 6.4.
5. Checks (untimed, `failed` record and exit 3 on a mismatch): the initial commit tracks every shard file; after each change commit the committed paths equal the changed shards and the tree is clean.
6. Repository location `$GRAPHMGR_SPIKE_DATA/m7/<dataset>/`; every other copy is deleted before a job starts; fresh-repository mode at every size except s12m (so the s10k test covers the s1m path including `gc`); reuse mode at s12m (run 1 creates, run 3 deletes). `params.threads` is the host run's parallel degree `P` (git's own threading), `workers` 0, `gc` `none`, `parser` null.

#### 2026-12-13 18:49:00.000+01:00 - Owner decision: full hash files are committed

The owner decided on 2026-12-13 (relayed by the orchestrator): the full hash files `spike/perf/results/shared/hashes/<host>.json` (one per host, about 4.8 MB each) are committed, as README section 6.7 specifies, together with `results/shared/datasets.json`.

#### 2026-12-13 16:36:00.000+01:00 - Phase 140 decisions: generation, checks and dataset result files

- Generation: one generator process per dataset (not `--all`), so that wall time and peak RSS are recorded per dataset; the model of a size and ratio is therefore built once per width (about 7 s extra per s12m pair). The data is identical either way (cross-host hash check).
- `check_dataset.py` also runs on all s1m and s12m datasets on every host (orchestrator decision after the Task 140.105 summary: about 9 minutes and up to 16 GiB per s12m dataset on nxt); on jsys0 the checks run one at a time because of the other users.
- Dataset result files (orchestrator decision): the full per-file hashes are written as README 6.7 specifies (`results/shared/hashes/<host>.json`, about 4.8 MB each); whether they are committed is decided by the owner in the review of Task 140.120. The small, machine-readable summary `results/shared/datasets.json` feeds `RESULTS.md` (Phase 160); its per-dataset `digest` is the XXH3-64 over the sorted lines `<dataset>/<path> <xxh3-64>\n` of the host's hash file, so a dataset can be compared without the full files. File counts, bytes and lines come from reading every file on each host and are checked against `manifest.json` (the files not listed there are `manifest.json` itself).

#### 2026-12-13 15:13:00.000+01:00 - Owner decisions on README sections 6.3, 4.5, 8 and 9.7

The owner decided on 2026-12-13 (relayed by the orchestrator): (1) README 6.3: the evenly spaced part uses `k' = min(k, number of candidates)`, so no start list contains an id twice, and `expected/visited.jsonl` follows the lists; (2) README 4.5: the "about" line sizes are replaced by the means measured at s100k (email ~387, document ~380, person ~293, thread ~257, tag ~211, folder ~217, edge ~272 bytes); the Design Notes of this plan stay as history; (3) README 8: the reconcile statements (`delete_shard_nodes.sql`, `delete_shard_edges.sql`, `update_shard.sql`) are listed under M6c only; M6c-o only reads the cache (`select_all_*`), as in section 10; (4) README 9.7 describes the watchdog sampling as `memwatch.py` implements it: every 100 ms `VmRSS` and `VmHWM` from `/proc/<pid>/status`, a full PSS sum from `smaps_rollup` within a 10 % budget of one core (every poll for small trees) and always when the RSS sum exceeds the limit, stop decisions on PSS (PSS <= RSS), `pss_polls` logged, and the `MemAvailable` check against 5 % of `MemTotal` on every poll that did not stop for the limit.

#### 2026-12-13 14:52:00.000+01:00 - Phase 130 decisions: run infrastructure details

Implementation details within the approved README (open to change in the owner review of Task 140.120):

- Script names: `evict.py`, `memwatch.py` (not `watchdog.py`, which would shadow the `watchdog` package of the Python environment), `launcher.py`, `remote_run.py`, `hash_check.py`, `check_results.py`, `trivial_bench.py` (M0).
- Watchdog cost control: `smaps_rollup` costs about 16 ms of kernel time per GiB resident on nxt (6 ms on jsys0), so a literal PSS sum every 100 ms would occupy a core at s12m. Every 100 ms poll reads the cheap `status` (`VmRSS`, `VmHWM`) of every process; a full PSS sample runs whenever it fits a 10 % duty budget of one core (every poll for small trees) and always when the RSS sum exceeds the limit. Since PSS <= RSS, the stop decision equals a PSS check at every poll; only the PSS peak of large trees is sampled less often (`pss_polls` in the job log). Levels of 16 or more processes are read by 4 threads (one poll over 120 processes 6 to 8 ms median; 10 ms would be exceeded without). The tree comes from `/proc/<pid>/task/<tid>/children`; the launcher is a child subreaper, so orphans stay in the tree. `VmHWM` is the last value seen per process (wait4 `ru_maxrss` is not used: after fork and exec it includes the launcher's RSS).
- Near-limit rerun (REQ-008): a memory stop is rerun once when `|peak_pss - limit| <= 5 % of limit`.
- Launcher records: launcher-written `stopped`/`failed` records carry `job_id`, peaks, `machine_load`, `cached_share`, `seed`, `bench_commit` and `override`; the benchmark-set keys (`threads`, `workers`, `gc`, `parser`, `runtime`) are `null`; `skipped` records also have `job_id`, peaks and `machine_load` `null`. The schema requires the benchmark keys only on `ok` records. The launcher checks that benchmark records copy the job's identity fields and that `t1` matches the ready line; a mismatch or a schema failure turns the job into `failed` (`invalid records: ...`). Exit code 0 without records is `failed` (`no records`), exit 3 without a `failed` record is `failed`. A failed or stopped warm-up writes nothing.
- M0 (infrastructure tests): `lang` `shared`, variant `trivial[-<mode>]`, `lib` `none`, metrics `t1` and `entities`, Python runtime keys of section 11; the checker accepts these names for M0 only.
- Remote run: the commit is shipped by `git push` over ssh (nxt: local path) to `refs/spike/<sha>` of a private bare repository `$GRAPHMGR_SPIKE_DATA/repo.git` and checked out (`git init`, `fetch`, detached checkout) into `checkout/<sha>/`; no branch is pushed and GitHub is not involved. `--snapshot` ships a commit object of the working tree built with a temporary index (HEAD, branch and index untouched); the Phase 130 test results carry such snapshot commits as `bench_commit` (they are not on any branch). The batch runs detached (`setsid nohup`) under `flock` on `bench.lock` and is polled over ssh, so a lost connection does not kill it (`fetch` collects it later). The job builds the checkout's skeletons once (`setup_skeletons.sh`) and runs `env_capture.py --no-write` before every batch. `exec` runs a shell command in a checkout under the lock (dataset generation, host tests); `hashes` repeats the cross-host check (Task 160.100); `clean` removes checkouts.
- Pre-flight: before the first run on a host (`--preflight auto`: when `<dataset root>/preflight-ok.json` is missing or lists other datasets) the target host's hashes are recomputed under its lock, the other hosts' `results/shared/hashes/<host>.json` are reused (computed there if missing, with a non-waiting lock), all are compared, and a failure blocks the batch. The test hash files were written outside the repository and deleted.
- Test-only options (never for measured runs): launcher and remote run `--cap-seconds`, `--limit-bytes`, `--simulate-low-after` (the system check reports `system memory below 5 % (simulated)`), `--dataset-root`.
- Commit of test results: the M0 result files of ACC-006 and ACC-015 are committed under `spike/perf/results/shared/<host-run>/` (README 12.1 layout); job logs are not (ignored by `.gitignore`).
- Prepared-cache jobs (`prep-cache`), run copies and the M6c change application are implemented by the launcher; run copy and change application were tested at s10k (changed shards byte-exact, other shards still hard links, dataset unchanged); `prep-cache` can only be tested once a language benchmark implements it.

#### 2026-12-13 14:18:00.000+01:00 - Phase 120 decisions: generator and SQL details

Implementation details within the approved README (open to change in the owner review of Task 140.120):

- Streams: `<size>-r<ratio>/ids` (all node ids in creation order, then edge ids), `/nodes` (created, updated, a 64-bit content seed per node; the node text is rendered from its own stream seeded with that), `/edges`, `/writes/<list>`; width-dependent `<size>-r<ratio>-c<chars>/writes/m6c-<n>` and `/samples`. Uniform integers by Lemire's unbiased method; Zipf by integer weights `floor(2^44 / k)` and binary search, so no floating point is involved.
- Creation order: person, document, thread, tag, folder, email; type counts by integer percent. Variable edges: email and type drawn first, grouped by email, then dsts drawn email by email (distinct per email); edge order per email `from`, `to`, `in_thread`, `in_folder`, variable edges, then per document `in_folder`, `authored_by`. Tag `system` true in 10 %; thread `last_activity` = its `updated`; email `ref` folder part is a random word.
- Fixtures: the first entity of each type in creation order and its mutations; 14 valid controls and 18 invalid cases (the README list plus `edge-has-attachment-index-maximum`).
- SQL: no primary keys in `schema.sql`, so the id indexes (unique) are created with the others after the bulk insert; indexes `edge(src, type, dst)` and `edge(dst, type, src)` cover the traversals; `pragmas.sql` WAL, `synchronous = NORMAL`, `temp_store = MEMORY`, 256 MiB cache; `shard` rows inserted after each shard's rows; `select_all_*` in id order; M6c-o does not modify the cache (README section 10 defines no cache update). The C# SQL check lives in `spike/perf/dotnet/` as command `check-sql` (the generator has no packages).
- Start lists follow README 6.3 literally: where `k` exceeds the candidates (s10k: hop2 at all ratios, neighbours at r10), ids repeat, and `expected/visited.jsonl` repeats their lines (reported to the owner; no README change made).

#### 2026-12-13 13:50:00.000+01:00 - Owner approval of README.md (Task 110.110) and quick runtime summaries

The owner decided on 2026-12-13: (1) `spike/perf/README.md` is approved as written (Task 110.110, ACC-001); (2) the Phase 110 detail decisions of the entry "Phase 110 decisions: details the plan left open" are accepted with the README; (3) the Phase 100 choices are accepted: git pinned at 2.53.0 (not 2.53.1), and one `uv.lock` with the optional extra `gil` instead of two locked projects; (4) S9 stays: M1b runs completely despite the runtime estimate of README section 15; (5) new request: quick runtime summaries after the first runs, to see how close the section 15 estimates are. Decision 5 is implemented as a rule in README section 15 (summaries (a) after the s10k smoke runs of each language spike, (b) after its first complete host run per measurement group, (c) in this feature after the dataset generation on the first host and after the first M7 host run; each with estimated versus measured hours per group and the updated projection per host) and as Task 140.105 and Task 150.105 in this plan.

#### 2026-12-13 13:40:00.000+01:00 - Phase 110 decisions: details the plan left open (pending owner review, Task 110.110)

Decided while writing `spike/perf/README.md` (section numbers refer to it); all open to change in the owner review:

- Data (4): seed 20261213; xoshiro256** seeded by SplitMix64, one stream per purpose keyed by an ASCII string via FNV-1a-64, entity streams independent of the shard width; dataset name `s1m-r5-c3` (`r<ratio>`, `c<chars>`); `nodes = floor(N / (1 + ratio))`; node shares person 0.15, document 0.10, thread 0.15, tag 0.02, folder 0.03, email the remainder; fixed edges per email `from`, `to`, `in_thread`, `in_folder` and per document `in_folder`, `authored_by`; the remaining edges each go to a uniformly chosen email with type weights `to` 0.45, `cc` 0.30, `tagged` 0.15, `has_attachment` 0.10; Zipf exponent 1.0 for persons, folders and tags, uniform for threads and documents; no duplicate edges; timestamps 2016 to 2025, node `updated` up to 30 days after `created`, edge timestamps equal to the src node's `created`; `directed` always `true`; `attrs` per type as in section 4.5; deliberate `"`, `\`, `'`, `+`, `<`, `>`, `&`, `/` in some values to test serializers; only non-empty shards are written.
- Line sizes: edges are about 270 to 300 bytes, not about 200 as planned, because three UUIDs and two timestamps already take 156 bytes; nodes about 220 to 420 bytes.
- Files (6): schema directories `draft-07` and `draft-2020-12`, no `$id`; literal dot as `[.]`; fixtures as `fixtures/invalid-lines.jsonl` with parsed `entity`, explicit `schema` and `expected`, including 14 valid control lines; start lists as plain text, top-10 persons by total degree appended without duplicates; write lists as JSONL (`seq`, `kind`, `id`, `shard`, `field`, `old`, `new`), one file per use: M3 500 without and 500 with fsync, M4b 100, M4c 100, M6w 500, M6c 1/10/100 shards with one change each, M7 1/100/10 000; new `updated` = old + 1 s to 365 days, so lines keep their length and a change is a byte replacement; sample list holds every shard at s10k and s100k and 32 node plus 32 edge shards at s1m and s12m; additional `expected/counts.json` (needed for the count check) and `manifest.json` (no hashes; hashes by the hash check tool, so the generator needs no package).
- SQL (8): `:name` parameters; file names and table columns fixed as the contract for Phase 120; queries return the visited ids as rows.
- Protocol (9): one process per job (one repetition of one measurement, configuration, size and process-level series `cache` or `changes`); M2 measured in the M1 warm job; M1b warm only, validation per shard after parsing it in the same worker; launcher passes a job file path as last argument, `GRAPHMGR_SPIKE_T0_NS` and `GRAPHMGR_SPIKE_READY_FD` (inherited pipe); the benchmark writes `ready <ns>` and computes `t1` from the shared `CLOCK_MONOTONIC`; exit code 3 = benchmark-detected failure with its own `failed` record; benchmarks write records to a per-job file, the launcher fills the watchdog, load, cache, commit and override fields; run copies as hard-link trees (writes by temporary file and rename only); M6c and M6c-o use per-language prepared caches copied per job, with changed shards applied by the launcher before T0; warm = sequential pre-read; `cached_share` recorded; a stopped warm-up writes nothing and triggers nothing; a stop skips the remaining runs and series of the configuration at that size and all larger sizes; `failed` does not trigger skips; only the rerun of a near-limit memory stop is recorded.
- Catalogue (10): `neighbours` uses all edge types in both directions (start list contains all node types), `hop2` and `hop3` only `from`, `to`, `cc`; visited excludes the start; M5 and M6 run one untimed and one timed pass; M4 (s) is 1 000 stat sweeps and 100 median-shard hashes, M4 (h) cold and warm; M4c waits 20 ms between writes and measures from just before `rename`; M7 without warm-up, `.git` size as apparent bytes, `git gc` after the 10 000-change commit.
- Records (12): `ratio` and `shard_chars` as integers; `reason` always present (`null` when `ok`); `value` and `unit` `null` for non-ok records; metric `run` for job-level status records; series keys `cache`, `changes`, `fsync`, `kind`, `query` always present in `params`; latency metrics `<q>_p50/_p95/_p99/_count`; percentiles by nearest rank; times in ms; `lib` = `none` where no library is compared; hybrid composites `<load>+<sqlite>` only in reports; result files per batch, the newest batch wins for reruns; `M0` for infrastructure tests.
- Thresholds (14): judged on the median over runs (sums of medians for hybrid); T3 on the worse of node and edge; T6 on the p99 of the stat sweep.
- Runtime (15): estimate from assumed throughputs, to be replaced by smoke-run values; worst case of M1b counted as warm-up plus run 1 at the cap for every s12m configuration.

#### 2026-12-13 13:24:00.000+01:00 - Phase 100 decisions: pins, 3.14t lock mechanism, tool layout

- Pinned versions (latest stable on 2026-12-13 unless noted): .NET SDK 10.0.405 with runtime 10.0.16 (2026-12-08); uv 0.13.15 (2026-12-12); CPython 3.14.11 and 3.14.11t (python-build-standalone builds that uv 0.13.15 installs; build stamps identical on all hosts). git 2.53.0, not the newer 2.53.1: 2.53.0 is the system git on nxt and jsys1 (Ubuntu `1:2.53.0-1ubuntu1.2`, which already carries the CVE fixes of 2.53.1 as backports), so the plan's "system git where it matches, build on jsys0" holds; 2.53.1 would have required source builds on all three hosts. The 2.53.1 changes are security fixes only and do not affect local repository performance. The jsys0 build is upstream 2.53.0 without Ubuntu patches.
- NuGet: System.IO.Hashing and Microsoft.Data.Sqlite at 10.0.16, aligned with the pinned .NET 10 runtime, not the newer 11.0.x packages; JsonSchema.Net 9.7.2 and NJsonSchema 11.6.2 (latest). Transitive: SQLitePCLRaw 2.1.14, Newtonsoft.Json 13.0.3 and others, fixed by `packages.lock.json`.
- 3.14t lock mechanism (REQ-015): environment markers cannot tell 3.14 from 3.14t (uv 0.13.15 rejects `sys_abi_features`), but one `uv.lock` serves both builds: packages without a cp314t wheel go into the optional extra `gil`, installed only into the GIL environment (`uv sync --locked --no-build --extra gil`); the free-threaded environment is synced from the same lock without the extra. Two locked projects are therefore not needed. Wheel check: only orjson 3.13.0 has no cp314t wheel and is excluded for 3.14t; all others, including the transitive rpds-py 2026.9.1, have cp314t or pure wheels, and after importing all modules the free-threaded interpreter still runs without the GIL. To be documented in README.md in Phase 110: orjson excluded for 3.14t, so the free-threaded variants (`cpython-ft-st`, `cpython-ft-tp`) use the stdlib `json` parser and serializer, which makes the conditional variant `cpython-st-json` (FEAT feat-2-spike-py REQ-016) needed.
- Tool layout: uv, the CPythons and the jsys0 git live under `~/.graphmgr-spike/` (versioned subdirectories), the SDK in `~/.dotnet`; uv installs Python without links in `~/.local/bin`, so existing user tools are untouched. The NuGet and uv caches, the Python environments (`venv/cpython-<version>`) and temporary files are under the data directory on every host, not only on jsys1, for one uniform rule. Scripts are bash (setup) and stdlib-only Python run with the pinned CPython through `uv run --no-project` (environment capture).
- Version check: `env_capture.py` checks hostname, data directory, SDK, runtime, uv, git, both CPythons, the installed Python packages against `uv.lock` per environment, and the loaded NuGet assembly versions against `packages.lock.json`; overrides are `{"<host>": [{"item", "actual", "reason"}]}` in `versions.json`, accepted only for an exactly matching actual value and copied into `env/<host>.json`. The C# skeleton keeps an `env` command, used by the capture to read the runtime settings and the Microsoft.Data.Sqlite SQLite version.

#### 2026-12-13 13:20:00.000+01:00 - Owner approval of the plan

The owner approved this plan (together with FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-4-spike-cmp) on 2026-12-13 by starting implementation; the four plans are on `dev` (commit 6781a24). Status set to `progress`.

#### 2026-12-13 12:54:00.000+01:00 - Decisions after the second refinement review

The owner decided on 2026-12-13: (S1) Python measures M4c with `watchdog` and `inotify_simple`, C# with `FileSystemWatcher`; (S2) each language uses the SQLite of its own binding, the versions are recorded and differences named as a known limitation; (S3) no new thresholds for D4, which is decided on margins and qualitatively; (S4) D2 has three models (objects only, hybrid, SQLite only), the hybrid judged by sums of measured parts; (S5) M6c-o (objects loaded from the SQLite cache) is added, T1 for cache options judged at 10 changed shards; (S6) D6 is a feasibility check of the agreed git workflow; (S7) failure isolation is per line, and a shard with invalid lines is read-only for the API until fixed (design decision for the D4 DEC, not measured); (S8) the watchdog limits on the PSS sum of the process tree; (S9) M1b runs completely in all load variants, libraries, sizes, ratios, shard widths and host runs; (S10) cold-cache runs evict the data files only.

#### 2026-12-13 12:29:00.000+01:00 - Decisions after the refinement review

The owner decided on 2026-12-13: (R1) intermediate pull request into `dev` after Phase 140, final pull request after Phase 160; (R2) the shared SQL definitions and reference visited counts belong to this feature, so the language spikes do not depend on each other; (R3) this feature creates the locked project skeletons for C# and Python; (R4) memory is limited by a process-tree watchdog only, no cgroups; (R5) extra measurements M6c, M4b, M7 with 2-character shards, the SQLite-only model (M6d, M6w) and watcher latency (M4c); (R6a) all variants are shown side by side, none is chosen as the representative of its language; (R6b) one recommendation per host run, each host run being its own deployment class, and the owner chooses the target; (R7) the comparison and results become specmgr TXT documents, raw data is kept by a git tag; (R8) the new DECs fully supersede the old ones and carry still-valid parts forward, DEC 2c4a32c5 stays with a clarifying update. Applied without separate confirmation and open to reversal: M5 and M6 (built from the object store) run with 3-character shards only, because they do not depend on shard width.

#### 2026-12-13 11:58:00.000+01:00 - Planning decisions for the spike

The owner decided on 2026-12-13: (1) the shared parts get their own feature (this one); (2) one branch per feature, merged into `dev` by pull request, plans committed to `dev` after approval; (3) sizes s10k, s100k, s1m and s12m as fixed totals, with three complete ratio runs 1:3, 1:5 and 1:10; (4) the threshold table as shown in Design Notes, verdict per host run, with four host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`); toolchains installed in the home directory on all three hosts with identical pinned versions, git 2.53 built on jsys0, data on `/work` on jsys1; parallel steps use all cores, plus the `nxt-w8` run; (5) M1b schema validation measured completely, schemas limited to keywords that draft 7 and 2020-12 interpret identically, libraries JsonSchema.Net, NJsonSchema, jsonschema, fastjsonschema and jsonschema-rs, 30-minute cap per validation run; (6) memory limit of available memory minus 5 % of RAM, with a watchdog; (7) the unplanned `spike/` scaffold was deleted; (8) the comparison feature is created now.

### Related PRs / Commits

- [Issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3): tracking issue for this feature.
- [Issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1), [Issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2): the language spikes that depend on this feature.
- [Issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4): the comparison.
- [PR #5](https://github.com/dfch/biz.dfch.GraphMgr/pull/5): intermediate pull request (Phases 100 to 140), squash-merged into `dev` as dbb6c02 on 2026-12-13 (Task 140.120, ACC-014).

### More Information

The estimates that motivated the spike (memory per entity, rewrite cost per shard width, stat-sweep cost) come from the 2026-12-13 design discussion; they are deliberately not repeated, so that the measured numbers are not anchored on them.
