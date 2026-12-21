---
classification: null
created: '2026-10-13T04:10:30.730+02:00'
id: e40ca5ca-23be-4d13-b0dc-2012548312b5
status: superseded
type: req
updated: '2026-12-21T15:55:09.017+01:00'
version: 1.0.0
---

# Edge File Layout Sharded by Own Id

GraphMgr shall store each edge as a single file `links/<type>/<id[0:2]>/<id>.<ext>`; GraphMgr shall derive the shard directory of an edge from the first two characters of the edge's own id, not from src or dst.

## Description

Both nodes and edges are directory-sharded by 256 shard directories (id prefix, two hex characters). Sharding edges by their own random id, never by endpoint, spreads a single node's burst of edge creation evenly across shards instead of clustering it into one shard; sharding by endpoint would be the worst case for contention exactly during the confirmed create-node-then-wire-up-edges workflow.

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

10

## Tags

- storage
- edge
- sharding

## Source

First design discussion 2026-10-10/11 (first-conversation.md sections 5.2 and 5.5); DEC a6235507-22fa-4aed-a45e-d9707c0f13bd.

## Related Artifacts

### Requirements

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

  Supersedes this REQ as of 2026-12-21.

### Decisions

- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: Storage Layout: One File per Entity, 256 Id-Prefix Shards

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Git

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (Sharded JSONL Storage Layout). Reason: one file per edge under 256 directory shards is replaced by one line per edge in `edges/<prefix>.jsonl` with a 3-character prefix; the shard key (the edge's own id, never `src` or `dst`) and its reason are carried forward into the superseding REQ. The previous basis DEC a6235507-22fa-4aed-a45e-d9707c0f13bd is superseded. Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
