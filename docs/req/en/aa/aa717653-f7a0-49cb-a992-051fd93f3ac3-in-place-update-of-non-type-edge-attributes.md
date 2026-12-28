---
classification: null
created: '2026-10-13T04:09:53.462+02:00'
id: aa717653-f7a0-49cb-a992-051fd93f3ac3
status: superseded
type: req
updated: '2026-12-21T15:55:08.928+01:00'
version: 1.0.0
---

# In-Place Update of Non-Type Edge Attributes

WHEN an attribute of an edge other than type is changed through the API, GraphMgr shall update that attribute in place.

## Description

Non-type edge attributes (for example label or weight) do get updated in place; this is a real, recurring cost of the confirmed workload, not a rare case. In-place updates must cost O(1), independent of total edge count.

## Characteristics

1. Functional Suitability

## Level

SRS

## Priority

20

## Tags

- data-model
- edge

## Source

First design discussion 2026-10-10/11 (first-conversation.md section 5.2); DEC a6235507-22fa-4aed-a45e-d9707c0f13bd.

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

  Supersedes this REQ as of 2026-12-21.

### Decisions

- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: Storage Layout: One File per Entity, 256 Id-Prefix Shards

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): superseded by REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity). Reason: in-place update of all attributes except id, type and created now holds for every entity as part of the common core; the O(1) cost per update rested on one file per entity (DEC a6235507-22fa-4aed-a45e-d9707c0f13bd, superseded), while under sharded JSONL an update rewrites one shard (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856). Deciding DECs: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 and DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (draft, awaiting owner acceptance).
