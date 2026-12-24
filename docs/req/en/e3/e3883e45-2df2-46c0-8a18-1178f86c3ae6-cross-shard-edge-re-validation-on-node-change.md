---
classification: null
created: '2026-12-24T23:27:11.430+01:00'
id: e3883e45-2df2-46c0-8a18-1178f86c3ae6
status: draft
type: req
updated: '2026-12-24T23:48:36.748+01:00'
version: 1.0.0
---

# Dangling Edges

WHILE the `src` or `dst` of an edge line that is otherwise valid does not resolve to a valid node, or that node's type is not allowed at that end by the edge type, GraphMgr shall treat the edge as dangling: it shall keep the edge in the in-memory graph and its line unchanged in the shard file, mark and report it as dangling, not follow it in traversals, and not make its shard read-only; GraphMgr shall treat the edge as active again as soon as the condition no longer holds.

## Description

An edge's validity has two parts. Its own line can be checked without looking at other files: it parses, matches its type and lies in the right shard. Such local failures are invalid lines (REQ d20e1a61-7dad-4978-812b-53f35287acf4). Whether its endpoints exist and have allowed types depends on node lines in other shards (edges are sharded by their own id, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). That second part is a status, not an exclusion:

- An edge becomes dangling when a node line it references is removed, made invalid, or changed so that its type is not allowed at that end (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816), outside the API. It becomes active again when the node line is restored or fixed. The edge shard file does not change, and no shard becomes read-only because of a dangling edge.
- The edge stays a fully parsed object in the in-memory graph, so an API rewrite of its shard writes its line back unchanged (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86); nothing is lost, and no separate index of excluded edges is needed.
- A read of the edge by id returns it marked as dangling; traversals do not follow it (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa); GraphMgr lists all dangling edges with their reason (missing node, invalid node line, or endpoint type not allowed). In the optional SQL query index the edge keeps its row, with the flag `dangling` set (REQ 74be7451-2b4a-4173-827f-098ccf795fe4).
- The status is evaluated when an edge line is loaded and re-evaluated, for every edge that references a changed node, as part of the reload of a node shard (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7), under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). Readers see the result of the whole reload or nothing; how that is achieved is decided at implementation (DEC ad34e8d1-ba76-4176-affc-31f843d94961).
- Through the API, a dangling edge cannot be created or updated (REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816), but it can be deleted, and the cascade delete of its remaining node deletes it like any other edge (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7). API callers cannot choose ids (REQ 2026f706-e8cd-42c7-be67-db7746c16374), so a node deleted outside the API comes back only by restoring its line in the shard file.

An edge line that also has a local failure is an invalid line, not a dangling edge: it stays excluded until the line itself is fixed, whatever happens to its nodes.

## Characteristics

1. Reliability
2. Functional Suitability

## Level

SRS

## Priority

10

## Tags

- change-detection
- reliability
- validation
- integrity

## Source

Owner decisions of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100, 168.110 and 169.100; option B after the third review).

## Related Artifacts

### Requirements

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

### Risks

- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Notes

- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 168.110): created as "Cross-Shard Edge Re-Validation on Node Change". Reason: the cross-shard re-validation decided for review finding D4 was first added to REQ d20e1a61 (Task 167.100); the follow-up review split it into this REQ (S1), limited it to the reload path because API callers cannot choose node ids (E2), and added the index of excluded edge lines (E3), the SQL index rows (G1) and the write lock (G2).
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 169.100; option B): rewritten and retitled "Dangling Edges". Reason: the third review showed that treating an edge with a missing or disallowed endpoint as an invalid line, which locks its shard, needs an index of excluded edges, cross-shard locking and release, and special cases in the cascade delete. Such an edge now stays loaded and is marked dangling; its shard stays writable. The file name keeps the slug of the first title (ids are stable).
