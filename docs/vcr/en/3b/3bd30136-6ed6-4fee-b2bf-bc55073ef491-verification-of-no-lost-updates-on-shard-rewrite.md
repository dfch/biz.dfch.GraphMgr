---
classification: null
created: '2026-12-22T18:49:11.680+01:00'
id: 3bd30136-6ed6-4fee-b2bf-bc55073ef491
status: draft
type: vcr
updated: '2026-12-22T18:49:11.680+01:00'
version: 1.0.0
---

# Verification of No Lost Updates on Shard Rewrite

## Verifies

REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite

This record defines how it is verified that an API write never overwrites a change made outside the API: if the shard changed since GraphMgr last read it, GraphMgr reloads it before it applies the write.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A manual edit between read and API write is not lost

A change made outside the API to one line of a shard, not yet detected by the watcher or the sweep, is still in the shard after an API write to another entity of the same shard; the in-memory graph holds both changes.

#### Test Steps

1. Start GraphMgr with the watcher disabled and a throttle interval of one hour, so that out-of-band changes are not detected by themselves.
2. Pick two entities X and Y in the same shard S; read X through the core library.
3. Change an attribute of X in S with a plain file write that changes the file size.
4. Update an attribute of Y through the core library.
5. Assert that S holds both the manual change of X and the API change of Y, and that the core library returns both new values.

### AC-002 (Test): A manual edit that keeps the file size is not lost

The same holds when the manual change keeps the file size and only the modification time changes.

#### Test Steps

1. Repeat AC-001 with a change of X to a value of the same length.
2. Assert the same results as AC-001 step 5.

### AC-003 (Test): A write that the reload makes invalid is rejected

If the reload shows that the entity of the write was deleted outside the API, or that the shard now contains an invalid line, the write is rejected and the shard keeps the manual version.

#### Test Steps

1. As in AC-001, delete the line of Y from S outside the API; then update Y through the core library; assert that the write is rejected as "not found" and that S is byte-identical to the manual version.
2. Write an invalid line into S outside the API; then update X through the core library; assert that the write is rejected because S is read-only and that S is byte-identical to the manual version.

### AC-004 (Test): The check applies to every shard of a cascade delete

Before a cascade delete rewrites its shards, each affected shard that changed outside the API is reloaded, so that no manual change in any of them is lost.

#### Test Steps

1. As in AC-001, change an unrelated line in one of the edge shards of node A outside the API.
2. Delete A through the core library.
3. Assert that the manual change is still in that edge shard and that A and its edges are deleted.

### AC-005 (Inspection): Each write compares the shard's stat values with the manifest

Source inspection confirms that the write path compares the current stat values of every shard it rewrites with the values in the change-detection manifest, under the single write lock, before it rewrites the shard.

## More Information

Deciding DECs: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (one stat per write), DEC ad34e8d1-ba76-4176-affc-31f843d94961 (single writer; API writes among themselves are serialized), DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (a write rewrites the whole shard). Related REQs: REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, REQ fd11706d-0152-4319-aa9c-d9bb6935abed, REQ d20e1a61-7dad-4978-812b-53f35287acf4, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 (racy-mtime rule for changes within the timestamp resolution).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
