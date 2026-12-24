---
classification: null
created: '2026-10-13T04:25:07.686+02:00'
id: 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8
status: draft
type: uc
updated: '2026-12-24T23:28:38.919+01:00'
version: 1.0.0
---

# Edit Graph Data Outside the API

## Characteristic Information

### Goal in Context

As a developer, I want to edit shard files directly in my editor or bring changes in through git (pull, merge, checkout) without going through the API, so that manual fixes, bulk imports, and review-driven edits work naturally, and the running system picks them up without a restart.

### Scope

GraphMgr change detection (the two non-recursive directory watches on `nodes/` and `edges/`, the throttled stat sweep, the stat-then-hash check against the in-memory manifest, the reload of a changed shard into the in-memory graph and the optional SQL query index, and the per-line failure isolation).

### Level

User Goal

### Preconditions

- GraphMgr is running and has reported ready; its watches and its throttled sweep are active.
- The edits are made to shard files under `nodes/` or `edges/` in the data directory (one line of UTF-8 JSON per entity).

### Success End Condition

- The change (an entity line created, modified, or deleted) is reflected in the in-memory graph, in the optional SQL query index and in API query results, without a process restart, at the latest within the configured throttle interval plus the time to reload the shard.

### Failed End Condition

- An invalid line is excluded from the in-memory graph and reported; all other lines and shards load normally, the system stays up, and the shard holding the invalid line is read-only for API writes until a later detected change, or a re-validation of its edge lines after a node change, leaves it without invalid lines.

### Primary Actor

Developer (with a text editor and optionally git, outside the API).

### Secondary Actors

- Filesystem (watch events and stat results)
- Optional SQL query index (receives the rows of each reloaded shard)

### Trigger

A shard file is created, modified, or deleted on disk, whether or not the change is committed to any version control.

### Frequency

Supported path, used for manual fixes and bulk operations; most day-to-day writes go through the API.

## Main Success Scenario

1. The developer modifies, creates, or deletes entity lines in shard files directly (no git add, no git commit needed).
2. A directory watch reports the changed shard file (debounced by 100 to 300 ms), or the throttled stat sweep finds it.
3. GraphMgr compares mtime and size with the manifest and, if they differ, the content hash; a shard file that GraphMgr itself just wrote is not treated as an external change.
4. For each changed shard, GraphMgr parses and validates every line and replaces that shard's entities in the in-memory graph and, if enabled, that shard's rows in the SQL query index.
5. API queries reflect the change.

## Extensions

### Extension 2a. The watcher reports an overflow or an error, or many shards change at once (for example `git pull`)

1. GraphMgr runs a full stat sweep over all shard files instead of relying on single watch events.
2. Each changed shard is reloaded as in steps 3 and 4.
3. Return to step 5.

### Extension 2b. The data directory is on a network filesystem that does not deliver watch events reliably

1. The throttled stat sweep, the authoritative fallback, finds the changed shards at the latest after one throttle interval.
2. Return to step 3.

### Extension 3a. A shard file is only half-written when the event fires

1. The debounce window re-checks the stat; if the file is still changing, the check is deferred to the end of the window.
2. If lines still fail to parse or validate, they are handled as in Extension 4a.
3. The shard is checked again on its next detected change.

### Extension 4a. A line is invalid

1. A line that fails to parse, fails validation against its type, lies in the wrong shard, duplicates an existing id, or (for an edge) references a missing node or violates its endpoint constraints is an invalid line; merge-conflict markers left by git are invalid lines too.
2. GraphMgr excludes the entity from the in-memory graph, reports the line, and loads all other lines of the shard.
3. The shard is read-only for API writes until a later detected change, or a re-validation of its edge lines after a node change (Extension 4b), leaves it without invalid lines.

### Extension 4b. The changed shard removes, restores, changes or invalidates a node that has edges in other shards

1. As part of the reload and under the single writer lock, GraphMgr re-validates every edge line in any shard whose `src` or `dst` is that node, including edge lines that are currently excluded.
2. If the node was removed, made invalid, or changed so that an edge type no longer allows it, each such edge is an invalid line (Extension 4a): it is excluded and reported, its rows in the optional SQL query index are removed, and its shard is read-only for API writes, although the edge shard file did not change.
3. If the node was restored or fixed (its line put back or corrected outside the API), each such edge is valid again: it is re-admitted with its SQL index rows, and its shard is released as soon as none of its lines is invalid. Deleting the edge lines outside the API also releases their shards; API writes to them are rejected while they are read-only. (A node deletion through the API cascades to its edges instead.)
4. Return to step 5.

## Open Issues

- The watcher library is an implementation choice, not yet fixed.

## Related Information

### Notes

- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Cross-Shard Edge Re-Validation on Node Change
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits
- RSK 861a5931-fe72-4075-b9fd-372910de624e: Missed Watch Events on Network Filesystems and Watcher Overflow
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- Rewritten on 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items U6 to U9): two non-recursive directory watches and a throttled stat sweep instead of shard-level watches and a periodic poll; shard reload into the in-memory graph and the optional SQL index instead of index and embedding upserts; per-line isolation with a read-only shard instead of per-file; merge-conflict markers as invalid lines; the index-file precondition dropped (attachments are URIs, REQ 48bb3b36-18a3-44b9-808d-057d9da561e6); the dangling-edge policy (invalid line, owner decision of 2026-12-22 in RSK 6342b261) and the network-filesystem fallback (the throttled sweep) stated as decided; the link to the superseded DEC 3cccd4cb replaced by DEC 1aa08a7f; "data directory" instead of "repository working tree".
- Revised on 2026-12-23 after the feature review (FEAT feat-22-spec-followup, Phase 165): primary actor named "Developer"; Extension 5a worded to REQ d20e1a61 (the edge shard is released by a later change of that shard); the cross-shard re-validation of edges added as an open issue.
- Revised on 2026-12-24 (FEAT feat-22-spec-followup, Task 167.100): the cross-shard re-validation decided by the owner (REQ d20e1a61 extended); Extension 5a describes it, and the open issue is closed.
- Revised on 2026-12-24 after the follow-up review (FEAT feat-22-spec-followup, Task 168.140): the former Extension 5a is now Extension 4b (it is handled at step 4) and follows REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6 (reload path only, SQL index rows, writer lock, node changed or invalidated too); restoring means putting the node line back outside the API (API callers cannot choose node ids); deleting the edge lines is outside the API.

### Assumptions

- The data directory is the canonical location; the developer edits in place. It may or may not be a git working tree.
- Editors may save via rename, producing CREATE plus DELETE plus MODIFY for one logical save.
