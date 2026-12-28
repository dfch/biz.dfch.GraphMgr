---
classification: null
created: '2026-10-13T04:10:16.816+02:00'
id: 41498f3b-3061-43d1-b910-44cc5d859409
status: superseded
type: req
updated: '2026-12-21T15:55:08.975+01:00'
version: 1.0.0
---

# Node Folder Layout with Attachments

GraphMgr shall store each node in a folder `nodes/<type>/<id[0:2]>/<id>/` containing a convention-named index file with the node's attributes and optional sibling attachment files; GraphMgr shall treat attachment files as opaque payload, served on request, not parsed into the query index.

## Description

Nodes must be able to hold additional data files. Folder-per-node keeps the node/edge relationship unchanged while allowing arbitrary sibling attachments. Only the convention-named index file feeds the query index. This layout is precedented by the folder-per-entity design used for the one specmgr domain that needs multiple files.

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

10

## Tags

- storage
- node
- attachments

## Source

First design discussion 2026-10-10/11 (first-conversation.md section 5.5); DEC a6235507-22fa-4aed-a45e-d9707c0f13bd.

## Related Artifacts

### Requirements

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

  Supersedes this REQ as of 2026-12-21.

- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Attachments by URI

  Supersedes the attachment part of this REQ as of 2026-12-21.

### Decisions

- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: Storage Layout: One File per Entity, 256 Id-Prefix Shards

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Git

### Risks

- RSK 380eb6dc-eb38-4046-8884-14b4058d6410: Inode Exhaustion on Fixed-Inode-Count Filesystems

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (Sharded JSONL Storage Layout); the attachment part by REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Attachments by URI). Reason: node folders with sibling attachment files are replaced by one line per node in a sharded JSONL file and by attachments referenced as URIs in separate storage providers; the previous basis DEC a6235507-22fa-4aed-a45e-d9707c0f13bd is superseded. Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856.
