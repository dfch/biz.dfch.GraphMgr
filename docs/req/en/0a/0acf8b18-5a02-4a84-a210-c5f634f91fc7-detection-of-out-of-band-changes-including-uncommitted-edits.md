---
classification: null
created: '2026-10-13T04:12:25.143+02:00'
id: 0acf8b18-5a02-4a84-a210-c5f634f91fc7
status: draft
type: req
updated: '2026-12-31T16:05:33.768+01:00'
version: 1.1.0
---

# Detection of Out-of-Band Changes Including Uncommitted Edits

WHEN a data file is created, modified, or deleted outside the API, regardless of any version-control state, GraphMgr shall detect that change and reload the affected shard into the in-memory graph and, if enabled, into the SQL query index, at the latest within the configured throttle interval plus the time the reload waits for the single write lock plus the time to reload the shard.

## Description

Detection must work for the full set of scenarios: uncommitted edit, local commit, pull or merge from a remote, history rewrite, and a data directory that is not under version control at all (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37). Version-control state plays no role (REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5). The mechanism is two directory watches plus a throttled stat sweep (REQ fd11706d-0152-4319-aa9c-d9bb6935abed, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5); only the changed shard is reloaded, and its rows of the SQL query index are updated (REQ 74be7451-2b4a-4173-827f-098ccf795fe4). If the reloaded shard is a node shard, the re-evaluation of the dangling state of the edges of its changed nodes is part of the reload and can change that state, and the `dangling` flag of their SQL rows, for edges in other shards (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6); their shard files do not change. If watcher events are lost, the staleness is bounded by the throttle interval plus one sweep. Measured staleness with the watcher (C#, event plus reload of one shard, p99): 13.5 to 90.5 ms at s1m and 243 to 879 ms at s12m (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.3).

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- change-detection

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 4); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index

### Decisions

- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten. Reason: a change reloads the affected shard into the in-memory graph and, if enabled, into the SQL query index (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), within the configured throttle interval (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5); "tracked file" and the staged/committed wording are replaced by "data file, regardless of any version-control state", because git is optional. The link to DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 replaces the link to the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Task 135.120 follow-up): statement changed from "at the latest within the configured throttle interval" to "at the latest within the configured throttle interval plus the time to reload the shard". Reason: the throttle interval bounds only when a change is detected; the reload of the affected shard comes on top and takes up to 879 ms (p99) at s12m (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.3), so the earlier bound could not be met for short throttle intervals. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
- 2026-12-24 (FEAT feat-22-spec-followup, Task 168.110; review finding G1): Description only, statement unchanged. A node-shard reload includes the cross-shard re-validation of REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, which can change edges and SQL rows outside the reloaded shard. Updated on 2026-12-24 for option B (Task 169.150): it re-evaluates the dangling status of those edges.
- 2026-12-25, owner decision (FEAT feat-22-spec-followup, Task 161.130; fourth review G4): statement extended: the bound includes the time the reload waits for the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), because reloads now queue behind API writes, cascades, other reloads and full sweeps. Without write load that wait is zero.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 140.100): wording only: "dangling status" becomes "dangling state"; derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)).
