---
classification: null
created: '2026-12-21T15:49:28.979+01:00'
id: dbf313a2-9d40-4d7b-9938-2ebb4b43d816
status: draft
type: req
updated: '2027-01-02T08:51:05.467+01:00'
version: 1.1.0
---

# Edge Type Endpoint Constraints

IF the src or dst node of a proposed edge has a type that the edge type's definition does not allow at that end, THEN GraphMgr shall reject the edge creation; an edge type that declares no endpoint constraints shall allow any node types at both ends; an edge type that declares only one of `allowedSrcTypes` and `allowedDstTypes` shall allow any node type at the other end.

## Description

A JSON edge type declares the allowed source and target node types in the envelope around its JSON Schema (`allowedSrcTypes`, `allowedDstTypes`; owner decision K4 of 2026-12-21); a C# edge type declares them with attributes on its class (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). The check runs at edge write time, together with the check that src and dst exist (REQ c7f59a15-31f8-4f10-adc4-becd73deb675). Because src and dst are immutable and the type of a node is immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374), a constraint that held at creation keeps holding through the API. An edge in a shard file that violates its constraints (for example after a manual edit of the edge or of one of its nodes) is a dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): it stays loaded and is reported, but is not followed by traversals.

For a node whose type does not resolve (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0), the check uses the node's stored type string. If the constraint cannot be decided from the type string alone, the edge creation is rejected (fail closed; how constraints are expressed in detail is open, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050; DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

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

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: edge types need to restrict which node types they connect; owner decision K4: the JSON type envelope holds `allowedSrcTypes` and `allowedDstTypes`. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.120 follow-up): statement extended: an edge type that declares no endpoint constraints allows any node types at both ends (constraints are opt-in). Reason: the earlier statement left that case open, so it could not be verified. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.130): statement extended: an edge type that declares only one of `allowedSrcTypes` and `allowedDstTypes` allows any node type at the other end (each end is constrained on its own). Reason: the statement left that case open, so it could not be verified (VCR 5bd9544e-02d2-4f99-a96b-452c584a99c8). Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 161.140; fourth review E1): Description only, statement unchanged. An edge that violates its constraints in a shard file is a dangling edge, not an invalid line (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6; option B, owner decision of 2026-12-24).
- 2027-01-01, owner decision after the review of PR #52 (GitHub issue #51): Description only: the check for a node whose type does not resolve uses its stored type string and fails closed (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040). The statement is unchanged.
- 2027-01-02 (GitHub issue #51, second review of PR #52): Description only: the paragraph on nodes whose type does not resolve is separated from the previous one and cites REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0. The statement is unchanged.
