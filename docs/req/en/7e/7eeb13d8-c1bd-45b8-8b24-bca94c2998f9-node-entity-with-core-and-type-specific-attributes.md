---
classification: null
created: '2026-10-13T04:06:39.293+02:00'
id: 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9
status: draft
type: req
updated: '2026-12-31T14:48:02.188+01:00'
version: 1.1.0
---

# Node Entity with Core and Type-Specific Attributes

GraphMgr shall store each node as a typed entity with the additional core attribute `files`, a list of zero or more absolute URIs without duplicates, kept in the given order.

## Description

The common core attributes (id, type, name, description, category, status, labels, created, updated) and the type-specific attributes are defined by REQ 2026f706-e8cd-42c7-be67-db7746c16374; a node adds only `files` (named `attachments` until the owner decision of 2026-12-28, QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080). Duplicates are compared as URI text (ordinal); how the list is changed is specified in REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329. The content is not stored in the shard files; the URIs are resolved by storage providers (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6). One node is one line of a node shard file (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53), which corresponds to what a classic database would keep in a single table row.

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

10

## Tags

- data-model
- node

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 3.1); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Files by URI
- REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329: List Changes and Conditional Writes
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten. Reason: the common core of nodes and edges moved to REQ 2026f706-e8cd-42c7-be67-db7746c16374 (which adds name and description); a node adds the optional `attachments` core attribute, a list of absolute URIs, because attachments are no longer files in a node folder (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856). Deciding DECs: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 and DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.110), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0060 and 1.0080: statement changed: the core attribute `attachments` is renamed `files`, a list of zero or more absolute URIs without duplicates in the given order; the list of common core attributes follows REQ 2026f706-e8cd-42c7-be67-db7746c16374 (no `schema_version`; category, status, labels).
