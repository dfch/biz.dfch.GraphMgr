---
classification: null
created: '2026-12-21T15:49:10.345+01:00'
id: c555b7c1-c3ab-4f28-a38c-ec1bb1003e53
status: draft
type: req
updated: '2026-12-31T16:08:30.888+01:00'
version: 1.1.0
---

# Sharded JSONL Storage Layout

GraphMgr shall store nodes in `nodes/<prefix>.jsonl` and edges in `edges/<prefix>.jsonl` under the data directory, where `<prefix>` is the first three characters of the entity's own lowercase id, never derived from `src` or `dst`; within a shard, lines shall be sorted by id in ordinal order, and an API write shall rewrite only the shard that holds the written entity.

## Description

This is the layout of DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, as measured by the perf spike: shard width 3, at most 4 096 shard files per kind and 8 192 in total. Each entity is one line of UTF-8 JSON (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86). The shard key is the entity's own random id, never an endpoint of an edge, so that the burst of edges created for one node spreads evenly over the shards (carried forward from DEC a6235507-22fa-4aed-a45e-d9707c0f13bd and REQ e40ca5ca-23be-4d13-b0dc-2012548312b5). At width 3 a single write passes the spike threshold T3 on every host run except `jsys1` at s12m (2 of 3 cells, up to 1.26 of the limit; unexplained finding U1); the C# edge write p50 at s12m is 0.627 to 1.20 ms (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.3). The content of files is not stored in shard files (REQ 41498f3b-3061-43d1-b910-44cc5d859409, superseded; see REQ 48bb3b36-18a3-44b9-808d-057d9da561e6, "Files by URI"). An API write to a shard that changed outside the API first reloads it (REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a).

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

10

## Tags

- storage
- sharding
- jsonl

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ 41498f3b-3061-43d1-b910-44cc5d859409: Node Folder Layout with Attachments

  Superseded by this REQ as of 2026-12-21 (its attachment part by REQ 48bb3b36-18a3-44b9-808d-057d9da561e6).

- REQ e40ca5ca-23be-4d13-b0dc-2012548312b5: Edge File Layout Sharded by Own Id

  Superseded by this REQ as of 2026-12-21.

- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Files by URI
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite

### Decisions

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

### Risks

- RSK 380eb6dc-eb38-4046-8884-14b4058d6410: Inode Exhaustion on Fixed-Inode-Count Filesystems

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: the sharded JSONL layout of DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 replaces one file per entity; this REQ supersedes REQ 41498f3b-3061-43d1-b910-44cc5d859409 (node folder layout) and REQ e40ca5ca-23be-4d13-b0dc-2012548312b5 (edge file layout). Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 140.120): the link title of REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 follows its new title "Files by URI", and the Description says "the content of files" instead of "attachments". Nothing else changes.
