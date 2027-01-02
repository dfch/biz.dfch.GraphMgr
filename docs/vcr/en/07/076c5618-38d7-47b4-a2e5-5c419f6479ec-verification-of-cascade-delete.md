---
classification: null
created: '2026-12-22T18:47:37.816+01:00'
id: 076c5618-38d7-47b4-a2e5-5c419f6479ec
status: draft
type: vcr
updated: '2027-01-02T09:41:33.468+01:00'
version: 1.1.0
---

# Verification of Cascade Delete

## Verifies

REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete

This record defines how the cascade delete of a node is verified: every edge whose src or dst is the node is deleted first, then the node; the deleted edges are reported; a dry run reports them without deleting; and if any affected shard is read-only, the whole delete is rejected before anything is removed.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Deleting a node deletes all its edges and the node, and reports the edges

A node with outgoing, incoming and self-loop edges in several edge shards is deleted with all these edges; the result lists exactly the deleted edge ids; all other edges stay.

#### Test Steps

1. Create nodes A, B, C and edges A→B, C→A, A→A and B→C, with edge ids in at least two different edge shards.
2. Delete A through the core library.
3. Assert that A, A→B, C→A and A→A can no longer be read and that their lines are gone from the shard files.
4. Assert that the result lists exactly the ids of A→B, C→A and A→A, and that B→C is unchanged.
5. Delete a node with no edges; assert that it is deleted and the reported list is empty.

### AC-002 (Test): Edges are removed before the node, so an interrupted cascade leaves no dangling edge

When the cascade is stopped after any step (simulated crash), the shard files contain no edge whose src or dst names a missing node; the node may remain with fewer edges.

#### Test Steps

1. Create node A with edges in three edge shards.
2. For k = 1 to 4, copy the data directory, run the delete of A with a fault-injection hook that stops the process after the k-th shard rewrite, and start GraphMgr on the result.
3. Assert for every k that no edge references a missing node and that, while A still exists, only edges of A are missing.

### AC-003 (Test): A dry run reports the edges without deleting anything

A dry run of a node delete returns the same list of edges as the real delete, and no file or entity changes.

#### Test Steps

1. Set up the graph of AC-001 and record the bytes of all shard files.
2. Run the delete of A as a dry run; record the reported edge ids.
3. Assert that all shard files are byte-identical to step 1 and that A and its edges can still be read.
4. Run the real delete; assert that it reports the same edge ids as the dry run.

### AC-004 (Test): A delete that touches a read-only shard is rejected as a whole

If the node's shard or any shard that holds one of its edges is read-only (it contains an invalid line, REQ d20e1a61-7dad-4978-812b-53f35287acf4), the delete is rejected before any removal: no file and no entity changes, and the error names the read-only shard.

#### Test Steps

1. Set up the graph of AC-001; write an invalid line into the shard of edge C→A outside the API and wait for detection.
2. Record the bytes of all shard files and delete A.
3. Assert that the delete is rejected with an error that names the read-only shard, that all shard files are byte-identical, and that A and all its edges can still be read.
4. Repeat with the invalid line in the shard of A instead.

### AC-005 (Test): A delete that touches an entity whose type does not resolve is rejected as a whole

If the node or any of its edges is an entity whose type does not resolve, the delete is rejected before any removal: no file and no entity changes, and the error names the entity. Such an entity can also not be deleted directly (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

#### Test Steps

1. Set up the graph of AC-001 with edge C→A of a custom edge type T; stop GraphMgr, remove the definition of T, and start GraphMgr again.
2. Record the bytes of all shard files and delete A.
3. Assert that the delete is rejected with an error that names edge C→A, that all shard files are byte-identical, and that A and all its edges can still be read; assert that C→A keeps its stored type string and is marked `missingType`.
4. Attempt to delete C→A directly; assert that it is rejected and that no shard file changes.
5. Repeat with a custom node type for A whose definition is removed, and assert the same for the delete of A.

## More Information

Deciding DECs: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (the whole cascade is one write under the single write lock; this belongs to REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 and is verified in VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1) and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (read-only shards). Related REQs: REQ c7f59a15-31f8-4f10-adc4-becd73deb675 (no dangling edges), REQ d20e1a61-7dad-4978-812b-53f35287acf4, REQ 2026f706-e8cd-42c7-be67-db7746c16374. The owner accepted on 2026-12-21 that a crash can leave the node with fewer edges (AC-002). What happens to the files of a deleted node is open for the storage-provider DEC (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6) and is not verified here.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:41:12.456+01:00 - Citation (GitHub issue #51)

AC-005 cites REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0 (narrow review of PR #52).

### 2027-01-01 08:59:51.906+01:00 - Entities whose type does not resolve (GitHub issue #51)

New AC-005 for the changed statement of REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (owner decision of 2027-01-01): a delete that touches an entity whose type does not resolve is rejected as a whole, and such an entity cannot be deleted directly (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

### 2026-12-31 16:05:26.457+01:00 - Wording (FEAT feat-48-node-edge-spec (Task 140.120))

Wording only: "attachments" becomes "files" (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6, "Files by URI"; QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080).

### 2026-12-22 19:04:14.992+01:00 - Reference to the new VCR of the single writer lock (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

`## More Information` now names VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1, which verifies that the whole cascade runs under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). No criterion changed.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
