---
classification: null
created: '2026-12-21T15:50:21.845+01:00'
id: 18ddd689-0fac-49dc-acac-1e46bbb31c37
status: draft
type: req
updated: '2026-12-23T11:02:56.618+01:00'
version: 1.0.0
---

# Operation Without Git

GraphMgr shall operate on a data directory that is not a git working tree and shall not run any git command; version control of the data directory is left to the user.

## Description

The user commits at stable states, and GraphMgr does not commit (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f). Git is optional: the data directory can be a git working tree or not, and change detection does not use git state (REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5). The shard files are deterministic plain text (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86), so they stay diffable when the user puts them under git. The git workflow is feasible with limits: at s12m a stable state of about 5 300 to 20 600 changes reaches a spike threshold T7 time (inferred; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.4); this is information for users of git, not a requirement on GraphMgr.

## Characteristics

1. Functional Suitability
2. Flexibility

## Level

SRS

## Priority

10

## Tags

- git
- storage

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b: One Git Commit per API Write

  Superseded by this REQ as of 2026-12-21.

- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities

### Decisions

- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: GraphMgr never runs git, and git is optional; this REQ supersedes REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b (one git commit per API write). Deciding DEC: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f.
