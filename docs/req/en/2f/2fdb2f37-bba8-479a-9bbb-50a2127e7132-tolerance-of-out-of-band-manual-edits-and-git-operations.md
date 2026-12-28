---
classification: null
created: '2026-10-13T04:12:04.944+02:00'
id: 2fdb2f37-bba8-479a-9bbb-50a2127e7132
status: draft
type: req
updated: '2026-12-23T13:26:34.335+01:00'
version: 1.0.0
---

# Tolerance of Out-of-Band Manual Edits and Git Operations

GraphMgr shall tolerate direct manual edits and independent git operations (commit, pull, merge, rebase, checkout) made outside the API.

## Description

GraphMgr never runs git (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f): the user commits at stable states, and git is optional (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37). The data files must tolerate hand edits and independent git operations such as pushes, pulls, merges and rebases. This is a confirmed user requirement and the reason change detection is filesystem-level rather than git-state-based (REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). Bulk changes such as a `git pull` are absorbed by one full sweep (REQ fd11706d-0152-4319-aa9c-d9bb6935abed); invalid lines, including merge-conflict markers, are isolated per line (REQ d20e1a61-7dad-4978-812b-53f35287acf4).

## Characteristics

1. Functional Suitability
2. Flexibility

## Level

SRS

## Priority

10

## Tags

- git
- change-detection

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 3.5 and 6); reviewed in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): kept; description and links changed. Reason: the statement still holds; the description no longer says that the API commits on every write, because GraphMgr never runs git and git is optional. The links to DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f replace the link to the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef. Deciding DECs: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.130): checkout added to the git operations listed in the statement. Reason: a checkout rewrites the working tree like a pull or a merge, and VCR c42c8226-76f4-49b5-a59d-de92c57fd6ee (AC-002) already verified it. Deciding DECs: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
