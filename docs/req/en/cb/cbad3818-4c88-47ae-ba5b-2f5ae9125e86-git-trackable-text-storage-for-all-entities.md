---
classification: null
created: '2026-10-13T04:10:03.344+02:00'
id: cbad3818-4c88-47ae-ba5b-2f5ae9125e86
status: draft
type: req
updated: '2026-12-31T18:27:23.231+01:00'
version: 1.1.0
---

# Deterministic Plain-Text Storage of All Entities

GraphMgr shall persist every node and edge as one line of UTF-8 JSON in a plain-text shard file, written deterministically in the line format of DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (flat; camelCase keys; the core attributes in their pinned order, followed by the type-specific attributes in the order of their declaration; default values omitted; lines sorted by id in ordinal order; LF line endings; a final newline), so that rewriting an unchanged shard produces a byte-identical file; GraphMgr shall not require a binary database for persistence.

## Description

Precise, reviewable change tracking is the core driver of the project: every node and edge must be diffable, blamable, and revertable with standard tooling, which line-based diffs on binary database formats cannot provide. Deterministic output keeps the diff of a write to the lines that actually changed. The shard layout is in REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53. GraphMgr does not run git (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37); for users who put the data directory under git, a `.gitattributes` entry `*.jsonl text eol=lf` is documented, and GraphMgr does not write it. The content of files is not stored in shard files (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6).

The pinned order of the core attributes is `id`, `type`, `name`, `description`, `category`, `status`, `labels`, then `files` (node) or `src`, `dst` (edge), then `created`, `updated` (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21). A line that was edited by hand and is valid but not in this canonical form is kept as it is: an API write stores only the written entity in canonical form, writes the content of every other line of the shard back byte for byte, and does not rewrite a line whose values it does not change; when it rewrites a shard, it writes LF line endings and sorts the lines by id, so a shard with CRLF line endings or lines out of order changes only in its line endings and line order (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21, REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329).

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

10

## Tags

- storage
- git
- jsonl

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 1 and 6); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Files by URI
- REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329: List Changes and Conditional Writes

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "Git-Trackable Text Storage for All Entities". Reason: an entity is one line of UTF-8 JSON in a shard file, not a file of its own (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), and deterministic output keeps diffs small; `.gitattributes` is documented only, because GraphMgr does not run git (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f). Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.130): statement extended: the fixed order of the core attributes is named: id, type, schema_version, name, description, created, updated, then for edges src, dst, directed and for nodes attachments, then the type-specific attributes sorted by name. Reason: the statement fixed that there is one order but did not list it, so VCR 8b527b1a-6819-4074-b766-0facd8421c66 could check only that it is the same on every line. Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.130), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 5.0010, 7.0010 and 7.0020: statement changed: the fixed order with `schema_version`, `directed` and `attachments` and with type-specific attributes sorted by name is replaced by the line format of DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (flat, camelCase, pinned core order, type-specific attributes in declaration order, default values omitted). Description: the pinned order, and non-canonical hand-edited lines kept byte for byte. Deciding DEC: DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 150.110), owner decision on final review finding B5: "byte for byte" covers the content of each line; a rewrite of a shard writes LF line endings and sorts the lines by id. Description only; the statement already requires LF and the id order (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21, Updates of 2026-12-31).
