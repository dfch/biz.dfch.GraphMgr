---
classification: null
created: '2026-12-21T15:51:18.721+01:00'
id: 74be7451-2b4a-4173-827f-098ccf795fe4
status: draft
type: req
updated: '2026-12-31T18:27:28.934+01:00'
version: 1.1.0
---

# Optional Read-Only SQL Query Index

WHERE the SQL query index is enabled, GraphMgr shall answer read-only SQL queries over `nodes` and `edges` tables (core columns plus a JSON column for type-specific attributes) from an in-memory SQLite database that only GraphMgr writes; GraphMgr shall reject any statement that would modify data or the database, shall stop each query that exceeds a configurable run-time limit (default 10 s), and shall report the index as not ready until it is filled after start.

## Description

This is option B of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: an optional, switchable, read-only SQLite `:memory:` index next to the in-memory objects. The data directory is the sole source of truth; the index is derived state, rebuilt on every start (REQ 06f32855-c050-4fcd-8538-a3550ccff070) and kept in step on every write and every reload of a changed shard (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7). Only the core library writes it (REQ 1676df3d-7581-406f-8367-df24cb780bb6); SQL is never a write path. The read-only connection uses `PRAGMA query_only` and, for arbitrary client SQL, an authorizer that denies PRAGMA, ATTACH and writes, plus a progress handler or timeout against runaway queries (to be verified at implementation). Multi-hop API queries run on the objects (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa). A dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6) keeps its row in `edges`, with the column `dangling` set (a derived state, not a stored core attribute; derived states are never called "status", QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090); the reload of a node shard can change that flag in rows of edges in other shards.

Figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 6.2; inferred): the fill after ready takes about 49 to 74 s at s12m on one thread; the index adds up to about 6.0 to 6.3 GiB at s12m (an upper bound), so objects plus index need up to about 11.9 to 13.0 GiB. On small hosts the index can be switched off.

Categories and labels (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 4.0010): the `category` of an entity is a column with an SQL index in `nodes` and `edges`; the labels are rows of a separate table (for example `entity_labels` with the entity id, its kind and the label; name and columns are decided at implementation) with an SQL index on the label, so that a query by label is a join that uses the index. Date or duration attributes of custom types are queried here, through the JSON column, not through the entity filters of REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185.

## Characteristics

1. Functional Suitability
2. Security
3. Performance Efficiency

## Level

SRS

## Priority

20

## Tags

- query
- sqlite
- read-only

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185: Entity Filters
- REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f: Multi-Hop Query via Derived SQLite Index

  Superseded by this REQ together with REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa as of 2026-12-21.

- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL a72b270f-2caf-4654-bf72-9dfa750f26ea: Support Multi-Hop and Similarity Queries of the Graph

### Risks

- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: SQL serves ad-hoc queries from an optional read-only index filled after ready; together with REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa this REQ supersedes REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.120 follow-up): statement changed from "shall bound the run time of each query" to "shall stop each query that exceeds a configurable run-time limit (default 10 s)". Reason: "bound" named no limit and could not be tested; a configurable limit with a default can. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
- 2026-12-24 (FEAT feat-22-spec-followup, Task 169.150): Description only, statement unchanged. A dangling edge keeps its row in `edges` with the column `dangling` set (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
- 2026-12-25 (FEAT feat-22-spec-followup, Task 161.140; fourth review D3): Description only. `dangling` is a status column (a derived status), not a core column.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.140), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 and 4.0010: Description: the category column and the table `entity_labels` with their SQL indexes; custom date attributes are queried here; the column `dangling` is a derived state, no longer called "status". The statement is unchanged.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 150.110), owner decision on final review finding B9: the name and the columns of the labels table are an example, decided at implementation; that labels are in a separate table with an SQL index is decided (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 4.0010).
