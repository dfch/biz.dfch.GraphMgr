---
classification: null
created: '2026-12-25T00:23:24.806+01:00'
id: 975c2f85-799d-4ddd-bfec-53d2ec2d908d
status: draft
type: vcr
updated: '2026-12-25T00:46:29.357+01:00'
version: 1.0.0
---

# Verification of Id Allocation

## Verifies

REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8: Id Allocation

This record defines how id allocation is verified: GraphMgr allocates the id of every node and edge created through the API, ignores a caller-supplied id, never places a new entity in a read-only shard (also not one that turns read-only in the reload-before-write check), and rejects a create only when no writable shard of the entity's kind is left. Data that must lie in particular shards is prepared outside the API before start, because ids cannot be chosen through the API.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A caller-supplied id is ignored

#### Test Steps

1. Create a node and an edge through the core library, each with a caller-supplied id X and Y.
2. Assert that the created entities have lowercase canonical UUIDs different from X and Y, and that no entity with id X or Y exists.

### AC-002 (Test): Creates avoid read-only shards, for nodes and for edges

#### Test Steps

1. Before start, write one invalid line into each of 256 node shards and 256 edge shards outside the API; start GraphMgr and wait for ready.
2. Create 10 000 nodes and 10 000 edges between them through the core library.
3. Assert that all creates succeed, that no allocated id falls into a read-only shard, and that the 512 read-only shard files are byte-identical to step 1.

### AC-003 (Test): A candidate shard that turns read-only in the reload-before-write check is avoided

#### Test Steps

1. Through the diagnostic test hook of the allocator, fix the next candidate id so that it falls into shard S, which is writable.
2. Write an invalid line into S outside the API, then create a node through the core library before change detection has reloaded S.
3. Assert that the create succeeds with an id outside S, that S was reloaded by the reload-before-write check, and that S is read-only and byte-identical to the result of step 2.

### AC-004 (Test): A create is rejected only when no writable shard is left

#### Test Steps

1. Before start, prepare two valid nodes P and Q, and write one invalid line into each of the 4 096 node shards outside the API; start GraphMgr and wait for ready.
2. Create a node through the core library; assert that the create is rejected with an error saying that no writable node shard is left, and that no shard file changed.
3. Create an edge from P to Q through the core library; assert that it succeeds, because P and Q are loaded (valid lines in read-only shards) and the edge shards are writable.

### AC-005 (Inspection): The allocator draws, checks and redraws inside the write

Source inspection confirms that the allocator draws a lowercase canonical random UUID, runs the same shard check as every write (including the reload-before-write of REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a) under the single write lock, draws again while the candidate shard is read-only, and fails only when every shard of the kind is read-only.

## More Information

Moved from VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279 AC-007 (Typed Entity) on 2026-12-25 and extended (FEAT feat-22-spec-followup, Task 161.100). The all-read-only case uses 4 096 prepared shards instead of a test configuration with another shard width, because the width is fixed at 3 (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856). Related: REQ 2026f706-e8cd-42c7-be67-db7746c16374, REQ d20e1a61-7dad-4978-812b-53f35287acf4, REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-25 00:23:30.000+01:00 - Created

Created for the new REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (FEAT feat-22-spec-followup, Task 161.100), from VCR ff131e0d AC-007 with the edge case (fourth review I5), the reload-before-write case (D2) and the all-read-only case without a test switch (E3).
