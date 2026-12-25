---
classification: null
created: '2026-10-13T04:13:39.357+02:00'
id: 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5
status: draft
type: req
updated: '2026-12-23T13:26:34.240+01:00'
version: 1.0.0
---

# Git-Independent Change-Detection Basis

GraphMgr shall determine whether a file changed from filesystem content tracking (mtime and size prefilter, then content hash); GraphMgr shall not use git state as the basis for change detection.

## Description

The change-detection manifest maps each shard file to mtime, size, and content hash (one entry per shard file, 8 192 at shard width 3; DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). A cheap stat check pre-filters before paying for a full content hash; a fast non-cryptographic hash is sufficient because this is change detection, not a security use case. The rule is platform-neutral: the hash is of the xxHash family, available in .NET in `System.IO.Hashing`. Racy-mtime rule: a file whose mtime lies within the filesystem's timestamp resolution of the last scan is hashed even if mtime and size match, so that a change made within the same timestamp tick as the scan is not missed. Git plays no role in change detection; it is optional for the user (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37).

## Characteristics

1. Functional Suitability
2. Flexibility

## Level

SRS

## Priority

10

## Tags

- change-detection

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 4.2 and 4.3); reviewed in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): kept; description and links changed. Reason: the statement still holds (stat before hash is carried forward by DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5); the description adds the racy-mtime rule and states that the rule is platform-neutral (xxHash family in .NET `System.IO.Hashing`). The link to DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 replaces the link to the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
