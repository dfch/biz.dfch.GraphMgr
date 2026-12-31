---
classification: null
created: '2026-12-22T18:50:18.725+01:00'
id: 4e4ff198-784c-4cc0-ac52-46b72663d7f8
status: draft
type: vcr
updated: '2026-12-31T18:27:30.307+01:00'
version: 1.1.0
---

# Verification of Optional Read-Only SQL Query Index

## Verifies

REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index

This record defines how the optional SQL query index is verified: where it is enabled, GraphMgr answers read-only SQL queries over `nodes` and `edges` tables (core columns plus a JSON column for type-specific attributes) from an in-memory SQLite database that only GraphMgr writes, rejects every statement that would modify data or the database, stops each query that exceeds a configurable run-time limit (default 10 s), and reports the index as not ready until it is filled after start.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The index answers SQL over `nodes` and `edges` with core columns and a JSON column

With the index enabled and filled, `nodes` and `edges` have one column per core attribute and one JSON column for the type-specific attributes, and their rows equal the in-memory graph.

#### Test Steps

1. Enable the index, start GraphMgr on a populated data directory and wait until the index is filled.
2. Read the table definitions; assert the core columns and the JSON column.
3. Assert that `SELECT COUNT(*)` on each table equals the counts of the in-memory graph, and that a query by a core column and a query with `json_extract` on a type-specific attribute return the expected rows.

### AC-002 (Test): The index is an in-memory database that stays in step with the graph

The SQLite database is `:memory:`: no SQLite file is created. After API writes and after the reload of a shard changed outside the API, the rows equal the in-memory graph.

#### Test Steps

1. Record a recursive listing of the data directory and the working directories; start GraphMgr with the index enabled.
2. Create, update and delete entities through the core library, and change a shard outside the API.
3. After detection, assert that the rows of the changed entities equal the in-memory entities.
4. Assert that no new file was created (no `*.db`, `*.sqlite`, `-wal` or `-journal` file).

### AC-003 (Test): Statements that would modify data or the database are rejected

Each of the following is rejected and leaves the index unchanged: `INSERT`, `UPDATE`, `DELETE`, `REPLACE`, `CREATE`, `DROP`, `ALTER`, `CREATE TEMP TABLE`, `ATTACH`, `DETACH`, `VACUUM`, `REINDEX`, any `PRAGMA` (for example `PRAGMA query_only=0`), and a multi-statement text such as `SELECT 1; DELETE FROM nodes`.

#### Test Steps

1. Record the row counts and a checksum over all rows of both tables.
2. Submit each statement through the SQL query interface of the core library.
3. Assert that each is rejected with an error, and that the row counts and the checksum are unchanged.

### AC-004 (Test): A query that exceeds the run-time limit is stopped, with the default and with a configured limit

A query that would run longer than the run-time limit is stopped at the limit and reported; the limit is 10 s when none is configured and the configured value otherwise; a query that finishes within the limit is not stopped; GraphMgr keeps serving queries and writes.

#### Test Steps

1. Start GraphMgr with the index enabled and no run-time limit configured.
2. Submit a runaway query (an unbounded `WITH RECURSIVE` counter); assert that it is stopped with a time-limit error after at least 10 s and at most 10 s plus a tolerance of 10 percent.
3. Restart GraphMgr with a configured limit L of 2 s.
4. Submit the runaway query again; assert that it is stopped with a time-limit error after at least L and at most L plus 10 percent.
5. Submit a query that runs about 1 s (a bounded `WITH RECURSIVE` counter); assert that it completes with its result.
6. Assert that a following query and a write succeed.

### AC-005 (Test): The index reports not ready until it is filled after start

From start until the fill completes, SQL queries are answered with "not ready"; afterwards they are answered. GraphMgr itself reports ready before the fill completes (REQ 06f32855-c050-4fcd-8538-a3550ccff070).

#### Test Steps

1. Start GraphMgr with the index enabled on the reference data set s1m (synthetic, `spike/perf` at tag `spike-perf-results`).
2. Submit a SQL query every 100 ms from start until it is answered; assert that all earlier queries got "not ready" and that GraphMgr's ready came before the first answer.

### AC-006 (Test): With the index disabled, no index exists

With the index disabled, SQL queries are answered with "disabled", no SQLite database is opened, and all other functions work.

#### Test Steps

1. Disable the index and start GraphMgr.
2. Submit a SQL query; assert the "disabled" answer.
3. Run a write and a 2-hop traversal; assert that both succeed.

### AC-007 (Inspection): Only GraphMgr writes the index

Inspection confirms that the only connection with write access to the database belongs to the core library's write and reload paths, and that client SQL runs on a separate connection with `PRAGMA query_only`, an authorizer that denies writes, `PRAGMA` and `ATTACH`, and a progress handler or timeout.

### AC-008 (Test): Category column and labels table

#### Test Steps

1. Enable the index; create nodes and edges with categories and labels.
2. Assert that `nodes` and `edges` have a column `category` with an SQL index, and that the labels table has one row per label of each entity, with an SQL index on the label.
3. Change a label and delete an entity; assert that the labels table follows; assert with `EXPLAIN QUERY PLAN` that a query by label uses the index.

## More Information

Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (option B: optional, switchable, read-only SQLite `:memory:` index next to the objects). Related REQs: REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (multi-hop API queries run on the objects), REQ 06f32855-c050-4fcd-8538-a3550ccff070, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, REQ 1676df3d-7581-406f-8367-df24cb780bb6. This record replaces the index part of the deleted verification record with id 33cbec49-263d-4dbf-981d-3a52836100e9 of the superseded REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f (deleted on 2026-12-22).

The REQ sets the default run-time limit (10 s) but no fill time; the fill time is information here. Reference figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 6.2; inferred): the fill after ready takes about 49 to 74 s at s12m on one thread; the index adds up to about 6.0 to 6.3 GiB at s12m (an upper bound), so objects plus index need up to about 11.9 to 13.0 GiB, at most 0.81 of the T2 limit of 16 GiB (`spike/perf/README.md` section 14).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 18:27:00.733+01:00 - Labels table name open (FEAT feat-48-node-edge-spec (Task 150.110))

Owner decision on final review finding B9: AC-008 no longer names the table `entity_labels`; its name and columns are decided at implementation.

### 2026-12-31 14:50:51.764+01:00 - Category column and labels table (FEAT feat-48-node-edge-spec, Task 130.140)

Updated for the changed description of REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 4.0010): new AC-008 tests the category column and the table `entity_labels` with their indexes.

### 2026-12-22 19:04:14.992+01:00 - Run-time limit with default (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

Updated for the changed statement of REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (owner decision of 2026-12-22): "shall bound the run time of each query" became "shall stop each query that exceeds a configurable run-time limit (default 10 s)". AC-004 now tests the default limit of 10 s and a configured limit, and that a query within the limit is not stopped.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 74be7451-2b4a-4173-827f-098ccf795fe4 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
