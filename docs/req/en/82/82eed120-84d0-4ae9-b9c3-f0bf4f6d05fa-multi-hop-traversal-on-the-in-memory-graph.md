---
classification: null
created: '2026-12-21T15:51:05.190+01:00'
id: 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa
status: draft
type: req
updated: '2026-12-31T14:50:57.981+01:00'
version: 1.1.0
---

# Multi-Hop Traversal on the In-Memory Graph

GraphMgr shall support multi-hop traversal queries over the in-memory graph, following edges by type and direction from a start node up to a caller-given maximum depth, optionally filtered by node and edge type and by the entity filters of REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185; each node shall appear at most once in a result, even when the graph contains cycles.

## Description

The API queries (neighbours, 2-hop and deeper traversals) run on the in-memory objects, not on SQL (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9); the optional SQL query index serves ad-hoc queries (REQ 74be7451-2b4a-4173-827f-098ccf795fe4). On the objects the perf spike passed the thresholds T4 (neighbour query p99: 1 ms at s1m, 5 ms at s12m) and T5 (2-hop query p99: 50 ms at s1m, 500 ms at s12m) in C# at width 3 on every host run (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.2). Hard graph algorithms (for example weighted shortest path, centrality) are an open question of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (a .NET graph library or own code). Traversals do not follow dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6). An edge of an undirected type is followed from both ends, whatever the direction of the traversal (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56). A node or an edge that fails the filter of the traversal is not walked through (REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185).

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

10

## Tags

- query
- multi-hop
- in-memory

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f: Multi-Hop Query via Derived SQLite Index

  Superseded by this REQ together with REQ 74be7451-2b4a-4173-827f-098ccf795fe4 as of 2026-12-21.

- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL a72b270f-2caf-4654-bf72-9dfa750f26ea: Support Multi-Hop and Similarity Queries of the Graph

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: API multi-hop queries run on the in-memory objects, not through SQLite `WITH RECURSIVE`; together with the SQL query index REQ this REQ supersedes REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 161.140; fourth review I6): Description only, statement unchanged. Pointer to REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: traversals do not follow dangling edges.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.140), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0070, 1.0100 and 4.0010: statement extended: the entity filters of REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185 apply to traversals. Description: edges of undirected types are followed from both ends; an entity that fails the filter is not walked through.
