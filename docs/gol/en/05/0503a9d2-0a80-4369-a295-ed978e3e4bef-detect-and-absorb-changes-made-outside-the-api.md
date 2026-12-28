---
classification: null
created: '2026-10-13T03:49:53.960+02:00'
id: 0503a9d2-0a80-4369-a295-ed978e3e4bef
status: draft
type: gol
updated: '2026-12-24T23:52:12.131+01:00'
version: 1.0.0
---

# Detect and Absorb Changes Made Outside the API

GraphMgr detects changes to the data made directly in the data directory, including edits that are not staged or committed in any version control, and reflects them in query results without a process restart, without corrupting the rest of the graph.

## Description

Direct manual editing and independent git operations (pull, merge, checkout) are a supported write path (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132), so change detection is pure filesystem content tracking, decoupled from git (REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5). Git is optional: GraphMgr runs no git command, and the user commits at stable states (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f). Two directory watches and a throttled stat sweep find changed shard files, and GraphMgr reloads only those shards (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). A single invalid or half-written line never blocks the rest: it is excluded and reported, and only its shard is read-only for API writes until it is fixed (REQ d20e1a61-7dad-4978-812b-53f35287acf4). An edge whose node is removed or changed outside the API is not an invalid line: it is kept, marked dangling and reported, and its shard stays writable (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).

## Priority

20

## Tags

- change-detection
- reliability

## Source

User correction in session ses_ed8c0da78ffeLB78W5hsXJNOor (detection must work even when changes are not staged or committed); design recorded in `docs/history/first-conversation.md` sections 4 and 6; rewritten on 2026-12-23 (FEAT feat-22-spec-followup).

## Related Artifacts

### Requirements

- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

## More Information

Raises PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control.

## Notes

- 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d item G1): rewritten in place; title unchanged. Reason: "git serves as the history/audit layer only" with a reference to the git write-path decision, "in the working tree" and "a single bad or mid-write file" no longer hold: git is optional and GraphMgr runs no git (DEC 9bfe464d, REQ 18ddd689), the data directory need not be a working tree, and failure isolation is per line with a read-only shard (DEC 1aa08a7f, REQ d20e1a61). Source path `docs/history/` added; Related Artifacts added; PRB link with its current title.
- 2026-12-24 (FEAT feat-22-spec-followup, Task 169.150; third review E1): Description extended for dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): an edge whose node is removed or changed outside the API is kept and marked dangling and does not lock its shard; link added.
