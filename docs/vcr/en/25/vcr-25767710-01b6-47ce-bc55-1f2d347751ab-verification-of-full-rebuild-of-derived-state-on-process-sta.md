---
classification: null
created: '2026-10-13T04:19:24.124+02:00'
id: 25767710-01b6-47ce-bc55-1f2d347751ab
status: draft
type: vcr
updated: '2026-12-23T13:25:16.572+01:00'
version: 1.0.0
---

# Verification of Full Rebuild of Derived State on Process Start

## Verifies

REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start

This record defines how the start-up invariant "rebuild everything, persist nothing" is verified: on every process start GraphMgr rebuilds the in-memory object graph and the change-detection manifest from the shard files before it reports ready, fills the optional SQL query index from the object graph after ready when that index is enabled, and keeps no derived state across restarts. It also verifies the start-up time against the spike threshold T1.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): After start, the in-memory graph matches the data directory exactly

After ready, the in-memory graph contains exactly the valid entities of the shard files: the same node and edge counts, and identical attribute values for every entity of a sample, compared with an independent parse of the shard files.

#### Test Steps

1. Populate a data directory with at least 1 000 nodes and 3 000 edges in several shards.
2. Start GraphMgr and wait until it reports ready.
3. Compare the node and edge counts of the in-memory graph with the line counts of all `nodes/*.jsonl` and `edges/*.jsonl` files.
4. For 50 sampled entities, compare every attribute returned by the core library with the values parsed directly from the shard line.

### AC-002 (Test): A change made while the process is stopped is present after start, even if mtime and size are unchanged

The manifest is built from scratch, not read from an earlier run: a change made while GraphMgr is stopped is served after the next start, also when the file keeps its earlier size and modification time.

#### Test Steps

1. Start GraphMgr, wait for ready, record the value of one attribute of entity E, and stop GraphMgr.
2. Change that attribute in the shard line of E to a value of the same length, then set the file's modification time back to its earlier value.
3. Start GraphMgr and wait for ready.
4. Assert that the core library returns the new value for E.

### AC-003 (Test): The change-detection manifest covers every shard file at ready

At ready, the manifest holds one entry for every shard file in `nodes/` and `edges/`, with the stat values of that file, so that an out-of-band change made directly after ready is detected.

#### Test Steps

1. Start GraphMgr on a populated data directory and wait for ready.
2. Read the manifest through the core library's diagnostic interface; assert that its set of paths equals the set of shard files and that each recorded size and modification time equals the file's current values.
3. Directly after ready, change one line of a shard outside the API and assert that the change is detected (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7).

### AC-004 (Test): The optional SQL query index is filled after ready, from the object graph

WHEN the SQL query index is enabled, GraphMgr reports ready before the index is filled, the index reports "not ready" until its fill completes, and after the fill its rows equal the in-memory graph. WHEN the index is disabled, no SQLite database is created.

#### Test Steps

1. Enable the SQL query index and start GraphMgr on the s1m reference data set.
2. Record the time of ready and the time at which the index reports filled; assert that ready comes first.
3. Between the two times, issue a SQL query and assert that it is answered with "not ready".
4. After the fill, assert that `SELECT COUNT(*)` on `nodes` and on `edges` equals the counts of the in-memory graph, and compare 50 sampled rows with the in-memory entities.
5. Restart with the index disabled and assert that no SQLite connection or database is created.

### AC-005 (Inspection): No derived state is persisted across restarts

Source inspection confirms that the in-memory graph, the manifest and the SQL query index are neither written to nor read from any persistent location at shutdown or start-up; the SQLite database is `:memory:` only.

#### Test Steps

1. Inspect the start-up and shutdown code paths for any read or write of persisted derived state (cache files, serialized graph, manifest file, SQLite file).
2. Record a recursive listing (paths and sizes) of the data directory and of the configured working directories before a start and after a stop; assert that GraphMgr created no file.

### AC-006 (Test): Start-up time to ready meets T1

Without validation before ready (validation policy P-c, REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c) and with a cold file cache, the time from process start to ready is at most 10 s on the reference data set s1m and at most 60 s on the reference data set s12m (synthetic, `spike/perf` at tag `spike-perf-results`), on each of the five reference host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`), for every ratio at shard width 3. Threshold T1 of `spike/perf/README.md` section 14; the SQL index fill after ready is not part of T1 for the objects model.

#### Test Steps

1. Load each of the datasets `s1m-r{3,5,10}-c3` and `s12m-r{3,5,10}-c3` with the C# implementation, with the file cache dropped before each run.
2. Measure the time from process start to ready; take the median over the runs of each cell.
3. Assert that each median is at most 10 s (s1m) or 60 s (s12m), and report the margin as limit minus value and as value / limit.

## More Information

Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (in-memory model, full rebuild on every start, option B with the SQL index filled after ready); change-detection manifest: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5. Related REQs: REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (optional SQL query index), REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c (validation policy; T1 with validation is verified there), REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f (embeddings are not part of this requirement).

Reference figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 6.5): the parallel loader `cs par` reached ready at s12m in 7.67 to 24.51 s (0.13 to 0.41 of the T1 limit) and at s1m in 0.662 to 2.01 s (0.07 to 0.20) on the five host runs. The SQL index fill after ready took about 49 to 74 s at s12m (inferred, one thread); it has no threshold.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:45:01.229+01:00 - Updated to the rewritten REQ (FEAT feat-4-spike-cmp, Task 135.120)

Rewritten for the new statement of REQ 06f32855-c050-4fcd-8538-a3550ccff070 (REQ walkthrough of 2026-12-21): the relational index and the embeddings are replaced by the in-memory object graph (before ready) and the optional SQL query index (after ready); embeddings are removed. New criteria for the manifest at ready, the index fill after ready, and the T1 start-up time on the spike reference data. Coverage changed from partial to full.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the accepted derived-state decision; coverage is none pending implementation.
