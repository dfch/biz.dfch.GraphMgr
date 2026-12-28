---
classification: null
created: '2026-10-13T04:06:57.981+02:00'
id: 3d4b0381-c825-474b-acaf-3ada75a0ee56
status: draft
type: req
updated: '2026-12-23T13:26:34.070+01:00'
version: 1.0.0
---

# Edge as First-Class Stored Entity

GraphMgr shall store each edge as a typed entity, separate from nodes, with the additional core attributes src, dst and directed (default true); src and dst shall be immutable.

## Description

Edges are not inline references inside node records. They are their own records, one line of an edge shard file each (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53), with UML-connector semantics: typed, directed (src, dst), and able to carry their own type-specific attributes such as label, multiplicity, navigability, or weight. The common core attributes (id, type, schema_version, name, description, created, updated) are defined by REQ 2026f706-e8cd-42c7-be67-db7746c16374. Because src and dst are immutable, an edge is reconnected by deleting it and creating a new edge. src and dst must resolve to existing nodes (REQ c7f59a15-31f8-4f10-adc4-becd73deb675) of allowed types (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816).

## Characteristics

1. Functional Suitability

## Level

SRS

## Priority

10

## Tags

- data-model
- edge

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 2 and 3.1); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten. Reason: the common core of nodes and edges moved to REQ 2026f706-e8cd-42c7-be67-db7746c16374; an edge adds src, dst and directed, and src and dst are immutable; an edge is a line in a shard file, not a file of its own (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856). Deciding DECs: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (first-class edges), DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 and DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.130): statement extended: directed defaults to true when it is omitted. Reason: the statement left the value of an edge created without directed open, so it could not be verified (VCR 05aaee87-40b0-4d7e-b572-67337dbd2aaf). Deciding DEC: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b.
