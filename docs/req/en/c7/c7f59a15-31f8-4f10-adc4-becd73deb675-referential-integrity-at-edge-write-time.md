---
classification: null
created: '2026-10-13T04:07:10.359+02:00'
id: c7f59a15-31f8-4f10-adc4-becd73deb675
status: draft
type: req
updated: '2027-01-02T08:51:05.370+01:00'
version: 1.1.0
---

# Referential Integrity at Edge Write Time

IF the src or dst of a proposed edge does not resolve to an existing node, THEN GraphMgr shall reject the edge creation.

## Description

Dedicated edge entities (rather than inline reference tags) let the API enforce referential integrity at write time: an edge whose endpoint is missing is never created through the API. This is a deliberate departure from the soft integrity of inline-tag designs, where dangling references are only flagged on read. Edits outside the API can still remove a node that edges reference; such edges are kept and marked dangling (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), and an API rewrite of their shard writes their lines back unchanged. The API rejects creating an edge to a missing node; an update of a dangling edge is allowed and leaves it dangling, because `src` and `dst` are immutable (owner decision of 2026-12-25).

A node whose type does not resolve is an existing node for this check: an edge can be created to or from it, because creating an edge does not change its endpoint nodes; whether its type is allowed at that end is REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- data-model
- integrity
- edge

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 3.1); DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b.

## Related Artifacts

### Requirements

- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Risks

- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): kept. Reason: the statement still holds under the new design; links added to the new REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (cascade delete, so that a node delete leaves no dangling edges) and REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint type constraints). Deciding DEC: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (first-class edges with referential integrity), still accepted.
- 2026-12-24 (FEAT feat-22-spec-followup, Task 169.150): Description only, statement unchanged. Edges whose node is removed outside the API are kept as dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6); the API rejects creating or updating them.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 161.140; fourth review D4 and G3): Description only, statement unchanged. "Never written to disk" qualified to "never created through the API" (an API rewrite writes dangling lines back unchanged); an update of a dangling edge is allowed (owner decision of 2026-12-25).
- 2027-01-01, owner decision after the review of PR #52 (GitHub issue #51): Description only: a node whose type does not resolve counts as an existing node (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040). The statement is unchanged.
- 2027-01-02 (GitHub issue #51, second review of PR #52): Description only: the paragraph on nodes whose type does not resolve is separated from the previous one and cites REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0. The statement is unchanged.
