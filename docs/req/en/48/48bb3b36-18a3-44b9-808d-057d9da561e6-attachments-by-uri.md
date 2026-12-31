---
classification: null
created: '2026-12-21T15:51:05.067+01:00'
id: 48bb3b36-18a3-44b9-808d-057d9da561e6
status: draft
type: req
updated: '2026-12-31T14:48:03.550+01:00'
version: 1.1.0
---

# Files by URI

GraphMgr shall let a node reference files by absolute URIs in its `files` core attribute, a list of zero or more URIs without duplicates in the given order, each resolved by the storage provider registered for its URI scheme; GraphMgr shall not store their content in shard files and shall not parse it into the in-memory graph or the query index.

## Description

Files are for nodes only (REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9); the attribute was named `attachments` until the owner decision of 2026-12-28 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080). The node folders with sibling attachment files of REQ 41498f3b-3061-43d1-b910-44cc5d859409 (superseded) are replaced by URIs: the shard line holds only the list of URIs, and the content lives in separate storage providers (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, context from the 2026-12-13 design discussion). The storage-provider model is open for a later DEC, including what happens to the files of a node when the node is deleted (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7). The perf spike did not measure files or storage providers (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 8).

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

30

## Tags

- node
- files
- storage-provider

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9: Node Entity with Core and Type-Specific Attributes
- REQ 41498f3b-3061-43d1-b910-44cc5d859409: Node Folder Layout with Attachments

  Its attachment part is superseded by this REQ as of 2026-12-21.

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete

### Decisions

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: owner decision: attachments are URIs resolved by storage providers, not files in node folders; this REQ takes over the attachment part of REQ 41498f3b-3061-43d1-b910-44cc5d859409. Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.110), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0060 and 1.0080: retitled "Files by URI" (formerly "Attachments by URI"; the slug stays); the attribute is `files`, a list of zero or more absolute URIs without duplicates in the given order (owner decisions of 2026-12-28 and 2026-12-31).
