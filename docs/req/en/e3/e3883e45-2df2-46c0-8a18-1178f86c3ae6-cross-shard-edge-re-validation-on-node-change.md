---
classification: null
created: '2026-12-24T23:27:11.430+01:00'
id: e3883e45-2df2-46c0-8a18-1178f86c3ae6
status: draft
type: req
updated: '2027-01-02T08:51:05.127+01:00'
version: 1.1.0
---

# Dangling Edges

WHILE the `src` or `dst` of an edge line that is otherwise valid does not resolve to a valid node, or that node's type is not allowed at that end by the edge type, GraphMgr shall treat the edge as a dangling edge: loaded in the in-memory graph with its line kept in the shard file (not changed or dropped because the edge is dangling), marked and reported with every reason that applies, not followed by traversals, and not making its shard read-only.

## Description

An edge's validity has two parts. Its own line can be checked without looking at other files: it parses, matches its type and lies in the right shard. Such local failures are invalid lines (REQ d20e1a61-7dad-4978-812b-53f35287acf4). Whether its endpoints exist and have allowed types depends on node lines in other shards (edges are sharded by their own id, REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). That second part is a derived state, not an exclusion. Because the statement holds only WHILE the condition holds, the edge is active again as soon as the condition no longer holds.

- An edge becomes dangling when a node line it references is removed, made invalid, or changed so that its type is not allowed at that end (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816), outside the API, or when the edge line itself is written outside the API with such an endpoint. It becomes active again when the node line is restored or fixed. Becoming dangling or active does not change the edge shard file, and no shard becomes read-only because of a dangling edge; an API update of the edge (allowed, see below) rewrites its line like any other update.
- The edge stays a fully parsed object in the in-memory graph, so an API rewrite of its shard writes its line back unchanged (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86); nothing is lost, and no separate index of excluded edges is needed.
- A read of the edge by id returns it marked as dangling; traversals do not follow it (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa); GraphMgr lists all dangling edges with every reason that applies (missing node, invalid node line, or endpoint type not allowed, for `src`, `dst` or both). In the optional SQL query index the edge keeps its row, with the column `dangling` set (REQ 74be7451-2b4a-4173-827f-098ccf795fe4).
- When the dangling state is evaluated, always under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2):
  - at start, after all node shards are loaded and before GraphMgr reports ready (REQ 06f32855-c050-4fcd-8538-a3550ccff070), so that the load order of the shards does not matter;
  - on the load or reload of the edge's own shard;
  - for every edge that references a changed node, as part of the reload of a node shard (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7);
  - for every edge that references a node that the background validation of policy P-c excludes after ready (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c), as part of that exclusion.

  Readers see the result of the whole reload or exclusion or nothing; this is achieved by copy-on-write (DEC ad34e8d1-ba76-4176-affc-31f843d94961).
- Through the API, a dangling edge cannot be created (REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816). It can be updated (owner decision of 2026-12-25), unless its own type does not resolve (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0): `src`, `dst` and type are immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374), so an update cannot change why the edge is dangling, and the edge stays dangling. It can be deleted, and the cascade delete of its remaining node deletes it like any other edge (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7), unless its own type does not resolve: such an edge cannot be deleted, and a cascade delete that would have to delete it is rejected (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).
- Types that do not resolve (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0): a node whose type does not resolve is a valid node for this REQ; whether its type is allowed at an end is decided from its stored type string. An edge whose own type does not resolve is followed in traversals like any other edge, as a directed edge; its endpoint constraints are unknown, so it is dangling only when a node it references is missing or invalid. How an existing edge is evaluated when a constraint cannot be decided from the stored type string of a node is open with QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050. API callers cannot choose ids (REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8), so a node deleted outside the API comes back only by restoring its line in the shard file.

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
- REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8: Id Allocation
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy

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
- 2026-12-25, owner decisions (FEAT feat-22-spec-followup, Task 161.110; fourth review S1, G1, G2, G3, I3): statement reduced to one obligation (treat as a dangling edge); "active again" follows from WHILE. Description: status evaluated at start after all node shards are loaded (G2) and on an exclusion by background validation under P-c (G1); every reason reported, also for both ends (I3); a dangling edge can be updated through the API and stays dangling (G3, owner decision of 2026-12-25); ids per REQ 0bdb2cfa.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 162.100; fifth review E1): the statement said the line stays "unchanged", which contradicted the allowed update; it now says the line is kept and not changed or dropped because the edge is dangling.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 140.100): wording only: the dangling state is not called a "status" ("a derived state", "the column `dangling`", "when the dangling state is evaluated"); derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)). The statement is unchanged.
- 2027-01-01, owner decisions after the review of PR #52 (GitHub issue #51): Description only: readers see a complete reload through copy-on-write (DEC ad34e8d1-ba76-4176-affc-31f843d94961); a dangling edge whose own type does not resolve cannot be deleted; a node whose type does not resolve is a valid node, and an edge whose type does not resolve is followed in traversals and is dangling only for a missing or invalid node (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040). The statement is unchanged.
- 2027-01-02 (GitHub issue #51, second review of PR #52): Description only: a dangling edge whose own type does not resolve cannot be updated either; the rules cite REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0. The statement is unchanged.
