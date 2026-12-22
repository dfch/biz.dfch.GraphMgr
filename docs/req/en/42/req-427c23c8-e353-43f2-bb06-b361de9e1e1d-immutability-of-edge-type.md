---
classification: null
created: '2026-10-13T04:07:19.192+02:00'
id: 427c23c8-e353-43f2-bb06-b361de9e1e1d
status: superseded
type: req
updated: '2026-12-21T15:54:53.904+01:00'
version: 1.0.0
---

# Immutability of Edge Type

GraphMgr shall not change the type of an existing edge in place; a type change shall be performed as deletion of the old edge and creation of a new edge.

## Description

Edge type is immutable once created. This simplifies schema handling: an existing edge record never needs re-validation against a different type's schema.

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

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): superseded by REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity). Reason: the immutable type now holds for every entity, nodes and edges, as part of the common core; a type change is a delete plus a create. The previous basis DEC a6235507-22fa-4aed-a45e-d9707c0f13bd is superseded. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (type definitions; draft, awaiting owner acceptance).
