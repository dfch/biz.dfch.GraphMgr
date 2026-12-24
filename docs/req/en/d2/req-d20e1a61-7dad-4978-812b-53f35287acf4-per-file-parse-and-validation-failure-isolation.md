---
classification: null
created: '2026-10-13T04:14:06.574+02:00'
id: d20e1a61-7dad-4978-812b-53f35287acf4
status: draft
type: req
updated: '2026-12-24T23:03:10.879+01:00'
version: 1.0.0
---

# Per-Line Parse and Validation Failure Isolation

IF a line of a shard file fails to parse, fails validation against its type, lies in the wrong shard, duplicates an existing id, or (for an edge) references a missing node or violates its endpoint constraints, THEN GraphMgr shall exclude that entity from the in-memory graph, report the line, continue loading all other lines and shards, and treat that shard as read-only for API writes until a later detected change of the shard, or a re-validation of its edge lines, leaves it without invalid lines; WHEN a node is created, changed or removed, through the API or by the reload of its shard, GraphMgr shall re-validate every edge line whose `src` or `dst` is that node, in whatever shard it is, and shall update the invalid-line status of those lines and the read-only status of their shards.

## Description

Hand edits and git operations outside the API can leave invalid lines (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132); merge-conflict markers are invalid lines. Failure isolation is per line, and a shard that contains invalid lines is read-only for the API until it is fixed (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, S7), so that an API rewrite of the shard cannot silently drop the invalid lines. No process crash results. Under the validation policy P-c (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c) an entity can be excluded after ready, when the background validation finds it invalid; the owner accepted this on 2026-12-21. A delete of a node whose cascade touches a read-only shard is rejected as a whole (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7). Edge lines depend on nodes in other shards: when a node is deleted out of band, the edges that reference it become invalid at once (and their shards read-only), and when the node is restored or created, through the API or out of band, those edges become valid again and their shards are released, without a change of the edge shard files. The in-memory graph knows the edges of each node, so the re-validation touches only those edges.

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

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 4.3); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Risks

- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "Per-File Parse and Validation Failure Isolation". Reason: with sharded JSONL an entity is a line, not a file; isolation is per line with a read-only shard until fixed (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5), which replaces the per-file isolation of the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef; the list of invalid-line conditions now also covers the wrong shard, duplicate ids, missing endpoint nodes and endpoint type constraints. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 167.100; review finding D4): statement extended. A node change, through the API or by a shard reload, re-validates the edge lines that reference that node in any shard, and the re-validation can release an edge shard. Reason: without it, an edge to a node deleted out of band was found only when its own shard was next reloaded, and restoring the node did not release the edge shard until that shard changed. Deciding: owner decision of 2026-12-24; consistent with DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (failure isolation per line).
