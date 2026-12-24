---
classification: null
created: '2026-12-22T19:08:56.634+01:00'
id: c1f00430-8325-4ba5-8f6e-2897ab28f6d1
status: draft
type: vcr
updated: '2026-12-25T00:46:22.472+01:00'
version: 1.0.0
---

# Verification of Single Writer Lock

## Verifies

REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock

This record defines how the single writer lock is verified: all API writes, including every step of a cascade delete, every shard reload (change detection, full sweep, reload before an API write) and every exclusion by background validation are serialized by one in-process write lock; reads do not wait for that lock; and a read sees the state either before or after each complete write, reload or exclusion, never a part of one. Data that must lie in particular shards is prepared outside the API before start, because ids cannot be chosen through the API (REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8).

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Concurrent writes are serialized and none is lost

Writes from many threads, of different types, to entities in the same shards, all take effect; at no time do two writes run inside the write path at once.

#### Test Steps

1. Outside the API, prepare a data directory with two node types and one edge type, 1 000 nodes of both types in a few node shards and 1 000 edges between them in a few edge shards; start GraphMgr on it and enable the write-path trace of the diagnostic interface (start and end of each write).
2. From 16 threads at once, make 1 000 writes each: updates of those nodes and edges, deletes of some edges, and creates of new nodes and edges (whose ids GraphMgr allocates).
3. Assert that the trace shows no two writes overlapping, that every accepted write is in the in-memory graph and in the shard files after the run, and that a restart loads the same state.

### AC-002 (Test): Every step of a cascade delete runs under the lock, without interleaving

While a cascade delete runs, no other write starts between its first and its last step.

#### Test Steps

1. Create a node n with 1 000 edges spread over many edge shards.
2. Start the cascade delete of n and, at the same time, 8 threads that keep creating and updating other entities in the same shards.
3. Assert from the write-path trace that no other write started between the first edge removal and the removal of n, and that afterwards no edge refers to n.

### AC-003 (Test): Reads do not wait for the write lock

Reads complete while a write holds the lock, and their latency stays within the spike limits for queries.

#### Test Steps

1. Start GraphMgr on the reference data set s1m (synthetic, `spike/perf` at tag `spike-perf-results`, `s1m-r3-c3`) and wait until it is ready.
2. Through the test hook of the write path, hold the write lock inside a write for 5 s.
3. During those 5 s, run the neighbour and 2-hop queries of the `spike/perf` M5 query lists through the core library.
4. Assert that all queries complete while the lock is held, with a neighbour p99 of at most 1 ms (T4, s1m) and a 2-hop p99 of at most 50 ms (T5, s1m); repeat on `s12m-r3-c3` with the limits 5 ms (T4) and 500 ms (T5).

### AC-004 (Test): A read never sees a part of a write

Concurrent readers only see states that lie before or after each complete write: a multi-attribute update is seen in full or not at all, and a cascade delete (one write, REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7) is seen in full or not at all.

#### Test Steps

1. Create 100 nodes with two attributes `a` and `b` set to the same counter value, and a node m with 200 edges.
2. One writer thread updates random nodes, setting `a` and `b` to a new common value in one update, 10 000 times; then it cascade-deletes m.
3. Eight reader threads read random nodes and the neighbours of m in a loop through the core library and, if enabled, through the SQL query index.
4. Assert that no read returned a node with `a` different from `b`, and that every read of m returned either m with all 200 edges or neither m nor any of its edges.

### AC-005 (Inspection): One in-process lock guards all write paths and reloads; reads take none

Source inspection confirms that every public write operation of the core library (create, update, delete, and every step of a cascade delete from the read-only check of the affected shards to the removal of the node), every shard reload (change detection, full sweep, reload before an API write), and every exclusion by background validation, acquires the same single in-process lock, that there is no type-level or other second write lock, and that the read paths (entity reads, traversals, SQL queries) acquire no lock that a write holds.

### AC-006 (Test): Shard reloads are serialized with API writes and with each other

A shard reload by change detection, by a full sweep, or before an API write never runs at the same time as an API write or another reload, and a reader sees a reload either complete or not at all. A change made outside the API while GraphMgr rewrites the same file can still be lost: GraphMgr's lock does not bind other processes, and the reload-before-write check of REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a only narrows that window. This criterion therefore sequences the outside changes; the remaining window is accepted (RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd).

#### Test Steps

1. Before start, prepare shards A and B outside the API, each with 100 entities written only by the API threads and 100 entities changed only from outside; enable the write-path trace of the diagnostic interface with entries for the start and end of each API write, each shard reload and each exclusion.
2. Start 8 writer threads that update the API-only entities of A and B through the core library, and 8 reader threads that read all 200 entities of A in one call (a shard-scoped list) in a loop.
3. From one outside process, change the outside-only entities of A and B 100 times each; before each change, wait until GraphMgr has reloaded the previous one (diagnostic interface), so that an outside write never races an API rewrite of the same file. Force 10 full sweeps meanwhile.
4. Assert from the trace that no two writes, reloads or exclusions overlapped; that the last API write and the last outside change of every entity are in the in-memory graph and in the shard files afterwards; and that no reader call returned a mix of entities from before and after one reload.

## More Information

Deciding DEC: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (write concurrency: single writer; type-level locking is wrong because a shard holds entities of many types). Related: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9; REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (cascade delete; VCR 076c5618-38d7-47b4-a2e5-5c419f6479ec), REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a (no lost updates on shard rewrite, including writes outside the API; VCR 3bd30136-6ed6-4fee-b2bf-bc55073ef491), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (single-write time against T3; VCR 36719e74-8826-423c-9fb8-eb6500ed3188).

AC-004 treats a cascade delete as one write for readers, as the Description of REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 states ("the whole cascade is one write under the single write lock"). Reference figures, information only (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.3): the C# edge write p50 at s12m was 0.627 to 1.20 ms at width 3, so the single writer allows about 1 000 writes per second (inferred, not measured as a throughput); the REQ sets no throughput limit, so none is tested here.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-25 00:47:00.000+01:00 - AC-001 step order (FEAT feat-22-spec-followup, Task 162.100)

AC-001 step 1 now prepares the data directory outside the API and then starts GraphMgr on it; step 1 and step 2 no longer contradict each other (fifth review E2).

### 2026-12-25 00:25:30.000+01:00 - Fourth review (FEAT feat-22-spec-followup, Task 161.120)

Summary covers reloads and exclusions by background validation (D1, G1). AC-001 step 2 prepares its data outside the API, because ids cannot be chosen (E2). AC-006 rewritten: outside changes sequenced against reloads, readers started and asserted per call, the remaining window for unsequenced outside writes stated (G5).

### 2026-12-24 23:50:00.000+01:00 - Shard reloads under the lock (FEAT feat-22-spec-followup, Task 169.140)

The statement of REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 was extended to every shard reload. AC-006 added; AC-005 (inspection) covers the reloads too. Coverage stays full.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
