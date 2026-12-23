---
classification: null
created: '2026-12-22T19:08:15.508+01:00'
id: 494aee61-dcb2-4574-adfe-1d1b6cc2210a
status: draft
type: vcr
updated: '2026-12-23T13:25:17.151+01:00'
version: 1.0.0
---

# Verification of Change Detection through Two Directory Watches and a Throttled Sweep

## Verifies

REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep

This record defines how the change-detection mechanism is verified: exactly two non-recursive OS-level watches, one on the node directory and one on the edge directory, whatever the number of entities; a stat sweep over all shard files at the configured interval as the authoritative fallback; a full sweep when the watcher reports an overflow or an error; and no treatment of GraphMgr's own writes as external changes.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Exactly two non-recursive watches, on `nodes/` and `edges/`

While GraphMgr runs, it holds exactly two OS-level watches, one on `nodes/` and one on `edges/`, both non-recursive; the count does not depend on the number of entities or shard files.

#### Test Steps

1. Start GraphMgr on the reference data sets s1m and s12m (synthetic, `spike/perf` at tag `spike-perf-results`, `s1m-r3-c3` and `s12m-r3-c3`) in turn, and on an empty data directory.
2. Read the watches of the process (on Linux: the inotify watch entries in `/proc/<pid>/fdinfo`; on Windows and macOS: the watcher list of the core library's diagnostic interface).
3. Assert that there are exactly two, on `nodes/` and `edges/`, in each case.
4. Create a subdirectory `nodes/sub/` and write a file into it outside the API; assert that no watch event is delivered for it and that no watch was added.

### AC-002 (Test): The stat sweep runs over all shard files at the configured interval

With a configured interval T, the sweep runs once per T and stats every shard file.

#### Test Steps

1. Configure T = 500 ms, start GraphMgr on `s1m-r3-c3`, and wait until it is ready.
2. Read the sweep counter and the number of files stat-ed per sweep from the diagnostic interface over a window of 10 T without changes.
3. Assert that the counter increased by 10 (plus or minus 1), and that each sweep stat-ed every shard file under `nodes/` and `edges/` (8 192 at width 3 when all prefixes exist).
4. Restart with T = 2 s and repeat; assert 10 (plus or minus 1) sweeps in 20 s.

### AC-003 (Test): The sweep is the authoritative fallback when no watch event arrives

A change for which the watcher delivers no event is detected by the next sweep.

#### Test Steps

1. Start GraphMgr with the watcher disabled through its test switch (sweep only), with interval T.
2. Modify one shard, create a new shard and delete a third, outside the API.
3. Assert that the next sweep, at the latest T after the changes, detects all three and that the changes are served after the reload (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7; VCR 7f0c025c-4469-4f99-a310-861fd3239789).

### AC-004 (Test): A watcher overflow or error triggers a full sweep

When the watcher reports a buffer overflow or an error, GraphMgr runs a full sweep at once, without waiting for the interval, and a change that was made while events were lost is detected by it; after an error the watch is re-established.

#### Test Steps

1. Configure a long interval T (60 s) so that a scheduled sweep does not interfere; start GraphMgr.
2. Through the test hook of the watcher, suppress the events of one out-of-band change of a shard and then raise an overflow (for .NET `FileSystemWatcher`: an `Error` event with `InternalBufferOverflowException`).
3. Assert that a full sweep starts within 1 s of the overflow and that the changed shard is reloaded.
4. Raise a watcher error of another kind (for example by deleting and recreating `edges/`); assert that a full sweep runs, that two watches exist again afterwards (AC-001), and that a following change under `edges/` is detected through a watch event.

### AC-005 (Test): GraphMgr's own writes are not treated as external changes

A write through the core library does not cause a reload of the written shard, an external-change report or a sweep result of "changed", although the watcher delivers events for it.

#### Test Steps

1. Start GraphMgr; read the reload counters per shard and the external-change counter from the diagnostic interface.
2. Make 1 000 writes through the core library (creates, updates and deletes of nodes and edges) over about 10 s, so that several sweeps run in between.
3. Assert that no reload counter and no external-change counter increased, and that no sweep reported a written shard as changed.
4. Then change one of the written shards outside the API; assert that this change is detected and reloaded.

## More Information

Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (option B: two directory watches plus a throttled stat sweep). Related: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (the shard files lie in two flat directories); REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 (detection and reload bound; VCR 7f0c025c-4469-4f99-a310-861fd3239789), REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 (what a sweep compares; VCR 60a5c7e2-fda7-420a-a732-3a3ad6037845), REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a (no lost updates; VCR 3bd30136-6ed6-4fee-b2bf-bc55073ef491), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53; RSK 861a5931-fe72-4075-b9fd-372910de624e.

Reference figures, information only (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.3, 5.5 and 6.4; `spike/perf/README.md` section 14): one stat sweep over the 8 192 shard files at width 3 costs about 2.5 to 5.9 ms (C#, M4 `stat_sweep` p50 to p99). It fails the T6 limit of 2 ms on every host run, which is why the sweep runs at a configured interval and not before every read; T6 is therefore not an acceptance limit here. The C# `FileSystemWatcher` had no buffer overflow in 6 000 events per host run (C# RESULTS 8), so AC-004 uses a test hook to provoke the overflow. The debounce of 100 to 300 ms and the single sweep for bulk changes such as a `git pull` are described in the REQ but are not part of its statement; the bulk case is exercised in VCR 7f0c025c-4469-4f99-a310-861fd3239789 (AC-003) and in VCR c42c8226-76f4-49b5-a59d-de92c57fd6ee (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132, AC-003). Network filesystems were not measured.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ fd11706d-0152-4319-aa9c-d9bb6935abed by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
