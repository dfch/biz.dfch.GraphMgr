---
classification: null
created: '2026-10-13T04:18:28.437+02:00'
id: 7f0c025c-4469-4f99-a310-861fd3239789
status: draft
type: vcr
updated: '2026-12-22T18:46:28.981+01:00'
version: 1.0.0
---

# Verification of Out-of-Band Change Detection Including Uncommitted Edits

## Verifies

REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits

This record defines how out-of-band change detection is verified: when a data file is created, modified or deleted outside the API, whatever the version-control state of the data directory, GraphMgr detects the change and reloads the affected shard into the in-memory graph and, if enabled, into the SQL query index, at the latest within the configured throttle interval.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): An out-of-band modification is served within the throttle interval

A change to one line of a shard file, made outside the API in a data directory that is not a git working tree, is returned by the core library, and by the SQL query index if enabled, at the latest when the configured throttle interval has passed after the change.

#### Test Steps

1. Configure a throttle interval T (for example 1 s), enable the SQL query index, start GraphMgr on a data directory that is not a git working tree, and wait until the index is filled.
2. Change an attribute value in one line of `nodes/<prefix>.jsonl` with a plain file write; record the time of the write.
3. At the time of the write plus T, read the entity through the core library and query its row through the SQL query index.
4. Assert that both return the new value.

### AC-002 (Test): Out-of-band creation and deletion of shard files are reflected

A new shard file written outside the API adds its entities; deleting a shard file removes its entities; both from the in-memory graph and, if enabled, from the SQL query index, within the throttle interval.

#### Test Steps

1. Write a new shard file `nodes/<prefix>.jsonl` with two valid node lines outside the API.
2. After T, assert that both nodes are returned by the core library and by the SQL query index.
3. Delete that shard file outside the API.
4. After T, assert that neither node is returned by either.

### AC-003 (Test): Changes are detected whatever the version-control state

Detection behaves the same for an uncommitted edit, a local commit, a `git pull` or `git merge` that adds and changes entities, and a history rewrite (`git reset --hard` to an earlier commit), in a data directory that is a git working tree.

#### Test Steps

1. Put the data directory under git, commit, and start GraphMgr.
2. Edit a shard without staging; after T, assert that the change is served.
3. Commit that edit with `git commit -a`; assert that the served state stays the same.
4. From a second clone, push a commit that adds a node and changes an edge; run `git pull` in the data directory; after T, assert that both changes are served.
5. Run `git reset --hard` to the first commit; after T, assert that the served state equals that commit.

### AC-004 (Test): Lost watcher events are caught by the throttled sweep

When the watcher delivers no event for a change, the throttled stat sweep still detects it within the throttle interval.

#### Test Steps

1. Start GraphMgr with the watcher disabled through its test switch (sweep only).
2. Change a shard outside the API.
3. After T, assert that the change is served.

### AC-005 (Test): Only the affected shard is reloaded

A change to one shard reloads that shard only.

#### Test Steps

1. With GraphMgr running, read the reload counters per shard from the core library's diagnostic interface.
2. Change one shard outside the API; after T, assert that its counter increased by at least one and that no other counter changed.

### AC-006 (Test): Watcher staleness stays within the throttle interval on the reference data

The time from an out-of-band change to the reloaded shard being served (event plus reload, p99) is at most the configured throttle interval, on the reference data sets s1m and s12m (synthetic, `spike/perf`), at shard width 3, on each of the five reference host runs.

#### Test Steps

1. Run the watcher staleness series (`notify_reload`, as in `spike/perf` M4) with the C# implementation on `s1m-r{3,5,10}-c3` and `s12m-r{3,5,10}-c3`.
2. Assert that the p99 of each cell is at most the configured default throttle interval.

### AC-007 (Inspection): Detection is filesystem-based, not git-state-based

Source inspection confirms that the change decision is derived from the directory watches and the manifest (stat values, content hash; REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5), and that no git command, git library or `.git` content feeds the change-detection path.

## More Information

Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (option B: two directory watches plus a throttled stat sweep); reload into the objects and the optional SQL index: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9. Related REQs: REQ fd11706d-0152-4319-aa9c-d9bb6935abed (mechanism), REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 (git-independent basis), REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (operation without git), REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a (no lost updates), REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (SQL query index).

Reference figures, information only (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.3 and 6.4; `spike/perf/README.md` section 14): watcher event plus reload of one shard, C#, p99: 13.5 to 90.5 ms at s1m and 243 to 879 ms at s12m. One stat sweep at width 3 costs about 2.5 to 5.9 ms (M4 `stat_sweep` p50 to p99); it fails the T6 limit of 2 ms on every host run, which is why the sweep is throttled and is not run before every read. The bound of this requirement is the configured throttle interval, not T6. AC-001 to AC-004 assume a throttle interval that is long compared with the reload time of one shard; at s12m a reload can take up to 879 ms (p99), so a throttle interval below about 1 s cannot be met there (see AC-006).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:45:01.229+01:00 - Updated to the rewritten REQ (FEAT feat-4-spike-cmp, Task 135.120)

Rewritten for the new statement of REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 (REQ walkthrough of 2026-12-21): "tracked file" and the git-state wording are replaced by "data file, regardless of any version-control state"; the poll interval plus debounce is replaced by the configured throttle interval; the node index files and node folders are replaced by shard files; reload into the in-memory graph and the optional SQL query index. New criteria for a directory that is not a git working tree, a history rewrite, lost watcher events, reload of the affected shard only, and the watcher staleness on the spike reference data. Coverage changed from partial to full.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the accepted change-detection decision; coverage is none pending implementation.
