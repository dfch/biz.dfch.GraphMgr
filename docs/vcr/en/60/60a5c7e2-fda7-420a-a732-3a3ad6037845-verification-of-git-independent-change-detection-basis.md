---
classification: null
created: '2026-12-22T19:09:57.965+01:00'
id: 60a5c7e2-fda7-420a-a732-3a3ad6037845
status: draft
type: vcr
updated: '2026-12-22T19:10:07.917+01:00'
version: 1.0.0
---

# Verification of Git-Independent Change-Detection Basis

## Verifies

REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5: Git-Independent Change-Detection Basis

This record defines how the basis of change detection is verified: whether a shard file changed is decided from filesystem content tracking, with mtime and size as a prefilter and then a content hash, including the racy-mtime case in which a change within the filesystem's timestamp resolution with equal size is still detected; and git state is not used, so detection works without any git state.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): mtime and size prefilter; the hash decides

A shard whose mtime and size are unchanged since the last scan (and whose mtime lies outside the racy window) is not hashed; a shard whose mtime or size changed is hashed; it is reported as changed only if its content hash differs from the manifest.

#### Test Steps

1. Start GraphMgr with the watcher disabled through its test switch (sweep only); wait until a sweep has run and at least the filesystem's timestamp resolution has passed.
2. Read the hash counter per shard from the diagnostic interface; let two sweeps run without changes; assert that no shard was hashed.
3. Change the content of shard A with a different size; assert that the next sweep hashes A, reports it as changed and reloads it.
4. Set a new mtime on shard B without changing its content (`touch`); assert that the next sweep hashes B, does not report it as changed, does not reload it, and records the new mtime in the manifest.

### AC-002 (Test): A change with equal size and equal mtime inside the timestamp resolution is detected (racy mtime)

A change made within the filesystem's timestamp resolution of the last scan, with the same size and the same mtime as recorded, is still detected, because such a file is hashed even though mtime and size match.

#### Test Steps

1. On a filesystem with a coarse timestamp resolution (for example exFAT or FAT32 with 2 s, or a test filesystem driver that rounds mtime to 1 s), start GraphMgr with the watcher disabled.
2. Directly after a sweep has recorded shard C, replace one character of a line of C by another character of the same byte length, and reset the mtime of C to the recorded value, within the same timestamp tick as the sweep.
3. Assert that a later sweep reports C as changed and that the new content is served.
4. Repeat on the local filesystem of the test host (nanosecond mtime) with the change made within its timestamp resolution; assert the same.

### AC-003 (Test): Detection works without any git state

Change detection gives the same result in a data directory that is not a git working tree, on a host without a `git` executable, and in a git working tree whose git state disagrees with the files.

#### Test Steps

1. Run AC-001 in a data directory that is not a git working tree, with no `git` executable on the `PATH` of GraphMgr; assert that it passes.
2. Put the data directory under git and commit; mark shard D as unchanged with `git update-index --assume-unchanged`, then change D; assert that GraphMgr detects the change although `git status` does not show it.
3. Remove the `.git` directory while GraphMgr runs and change shard E; assert that the change is detected.
4. Make a `git commit` without changing any file; assert that no shard is reported as changed.

### AC-004 (Inspection): The basis is stat values and a content hash; no git source

Source inspection confirms that the change decision uses only the manifest of mtime, size and content hash per shard file, that the hash is of the xxHash family from `System.IO.Hashing`, that the racy-mtime rule is applied with the timestamp resolution of the filesystem, and that no git command, git library or `.git` content is read by the change-detection path.

## More Information

Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (manifest per shard with mtime, size and content hash; stat before hash; xxHash family). Related REQs: REQ fd11706d-0152-4319-aa9c-d9bb6935abed (two watches and the throttled sweep that runs this comparison; VCR 494aee61-dcb2-4574-adfe-1d1b6cc2210a), REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (operation without git; VCR f0ca818c-8881-4636-9e29-53ee746bc75b), REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 (VCR 7f0c025c-4469-4f99-a310-861fd3239789 AC-007 inspects the same path from the detection side).

A change that keeps the size and whose mtime is set back to the recorded value outside the racy window is not detected by design; the REQ accepts this and this record does not test it. Reference figures, information only (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 6.4): one stat sweep over the 8 192 shard files at width 3 costs about 2.5 to 5.9 ms (C#, M4 `stat_sweep` p50 to p99, above the T6 limit of 2 ms, which is why the sweep is throttled); M4 also reports the hash time of one shard (`hash_one`). The REQ sets no time limit.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
