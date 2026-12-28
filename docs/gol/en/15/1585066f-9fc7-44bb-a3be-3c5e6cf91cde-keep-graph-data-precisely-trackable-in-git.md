---
classification: null
created: '2026-10-13T03:49:36.390+02:00'
id: 1585066f-9fc7-44bb-a3be-3c5e6cf91cde
status: draft
type: gol
updated: '2026-12-23T13:26:36.020+01:00'
version: 1.0.0
---

# Keep Graph Data Precisely Trackable in Version Control

GraphMgr keeps every node and edge as one deterministic line of plain text in a shard file, so that, when the data directory is under version control such as git, every change to the graph carries precise history, line-level diff and blame, reviewable with standard tooling.

## Description

Binary databases are excluded because line-based git diffs on binary blobs are meaningless. GraphMgr runs no git command, and git is optional (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f): the user commits at stable states. The data directory of text files is the single source of truth; the in-memory graph and the optional SQL query index are derived from it and can be rebuilt. One line per entity and deterministic writing (REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856) make diff and blame per entity. Direct manual edits and independent git operations outside the API are also supported (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132).

## Priority

10

## Tags

- storage
- version-control
- git
- audit

## Source

First user message of session ses_ed8c0da78ffeLB78W5hsXJNOor (2026-10-10); git write-path decision recorded in `docs/history/first-conversation.md` sections 3.5 and 6; rewritten by owner decision of 2026-12-22 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations

### Decisions

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

## More Information

Raises PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control.

## Notes

- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Phase 135; scope widened to this GOL): rewritten in place. Title changed from "Keep Graph Data Precisely Trackable in Git"; git stays the named example. Reason: the statement "every node and edge as a git-trackable text file" and the description "the API commits on every write it makes" no longer hold after the accepted DECs: one line per entity in sharded JSONL files (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, replacing the superseded DEC a6235507-22fa-4aed-a45e-d9707c0f13bd), GraphMgr runs no git and the user commits at stable states (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f, REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37), and the derived state is the in-memory graph plus the optional SQL index (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). Priority stays 10; tag `version-control` added; Related Artifacts added.
