---
classification: null
created: '2026-12-24T23:27:11.430+01:00'
id: e3883e45-2df2-46c0-8a18-1178f86c3ae6
status: draft
type: req
updated: '2026-12-24T23:27:11.430+01:00'
version: 1.0.0
---

# Cross-Shard Edge Re-Validation on Node Change

WHEN the reload of a node shard adds, changes or removes a node, or makes a node line invalid, GraphMgr shall, as part of that reload and under the single write lock, re-validate every edge line in any shard whose `src` or `dst` is that node, including edge lines that are currently excluded as invalid, and shall update their invalid-line status, the in-memory graph, the rows of the optional SQL query index and the read-only status of their shards before the result of the reload becomes visible to readers.

## Description

An edge line is valid only if its `src` and `dst` resolve to existing nodes whose types the edge type allows (REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816). Edges are sharded by their own id, so the edges of a node lie in other shards than the node (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). When a node line is deleted, restored, edited (for example its type) or made invalid outside the API, the validity of those edges changes although their shard files do not.

- Removing or invalidating a node makes its edges invalid lines at once: they are excluded and reported, and their shards become read-only for API writes (REQ d20e1a61-7dad-4978-812b-53f35287acf4).
- Restoring or fixing the node makes those edges valid again: they are re-admitted, and each of their shards is released as soon as none of its lines is invalid, without a change of the edge shard file.
- The in-memory graph finds the edges of a node that are currently valid. Edge lines that are excluded as invalid are not in the graph, so GraphMgr keeps a separate index of the excluded edge lines by their `src` and `dst` ids; re-validation uses both.
- The re-validation is part of the reload that triggers it (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7) and runs under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), so that no API write runs into an edge shard whose read-only status is changing, and readers see the graph before or after the whole reload, never a removed node with its edges still present.
- The optional SQL query index changes with it (REQ 74be7451-2b4a-4173-827f-098ccf795fe4): the rows of excluded edges are removed and the rows of re-admitted edges are added, also in shards that were not reloaded.

API writes do not need this: an API caller cannot choose a node's id (GraphMgr allocates it; REQ 2026f706-e8cd-42c7-be67-db7746c16374), type, `src` and `dst` are immutable, and an API delete of a node cascades to its edges (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7). A node deleted outside the API is therefore restored only by restoring its line in the shard file. One out-of-band node deletion can make many edge shards read-only (RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd).

## Characteristics

1. Reliability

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

Owner decision of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100 and 168.110; review findings D4, E2, E3, G1, G2 and S1).

## Related Artifacts

### Requirements

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

### Risks

- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Notes

- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 168.110): created. Reason: the cross-shard re-validation decided for review finding D4 was first added to REQ d20e1a61 (Task 167.100); the follow-up review split it into this REQ (S1), limited it to the reload path because API callers cannot choose node ids (E2, owner decision of 2026-12-24), and added the index of excluded edge lines (E3), the SQL index rows (G1) and the write lock (G2).
