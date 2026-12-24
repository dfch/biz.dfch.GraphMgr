---
classification: null
created: '2026-12-24T23:27:57.402+01:00'
id: 657d0942-365a-4472-bc77-a110b5949ac0
status: draft
type: vcr
updated: '2026-12-24T23:50:45.125+01:00'
version: 1.0.0
---

# Verification of Dangling Edges

## Verifies

REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges

This record defines how dangling edges are verified: an otherwise valid edge whose `src` or `dst` does not resolve to a valid node, or whose endpoint node type is not allowed, stays in the in-memory graph and unchanged in its shard file, is marked and reported as dangling, is not followed by traversals, and does not make its shard read-only; it is active again as soon as the condition no longer holds; the status is re-evaluated as part of the reload of a node shard; and an edge line with a local failure stays an invalid line.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Removing a node outside the API makes its edges dangling, not their shards read-only

When a node line is removed outside the API, the edges that reference it, in shards other than the node's, are dangling: they are still in the in-memory graph, marked and reported, not followed by traversals, and their shards stay writable and unchanged.

#### Test Steps

1. Prepare nodes N and M, N in shard A, and edges E1 and E2 from M to N, in shards B and C (both different from A); record the bytes of B and C.
2. Remove the line of N from A outside the API and wait for detection.
3. Assert that E1 and E2 can be read by id and are marked dangling with a reason that names the missing node, that both appear in the list of dangling edges, and that a traversal from M does not follow them.
4. Assert that B and C are byte-identical to step 1, and that an API update of another entity in B and in C succeeds.

### AC-002 (Test): Restoring the node makes its edges active again

When the node line is restored outside the API, its edges are active again without a change of their shard files.

#### Test Steps

1. Continue from AC-001 step 2.
2. Restore the line of N in A outside the API and wait for detection.
3. Assert that E1 and E2 are no longer marked dangling, are not in the list of dangling edges, and are followed by a traversal from M; assert that B and C did not change except for the API updates of AC-001 step 4.

### AC-003 (Test): A node edited by hand so that an edge type no longer allows it

When a node line is edited outside the API so that its type is no longer allowed at an end of an edge type, the edges of that type that reference it are dangling; reverting the edit makes them active.

#### Test Steps

1. Prepare an edge type T that allows only node type P at `dst`, node N of type P, and edge E of type T with `dst` N, in different shards.
2. Change the `type` of N outside the API to another node type Q (with a valid line for Q) and wait for detection.
3. Assert that E is marked dangling with a reason that names the endpoint type, and that its shard is writable.
4. Change the type of N back to P outside the API; after detection, assert that E is active.

### AC-004 (Test): A node line that becomes invalid makes its edges dangling

When a node line becomes an invalid line, the node is excluded and its shard read-only (REQ d20e1a61-7dad-4978-812b-53f35287acf4), while its edges are dangling and their shards stay writable; fixing the node line makes them active.

#### Test Steps

1. Prepare node N in shard A and edge E referencing N in shard B.
2. Break the JSON of N's line outside the API; after detection, assert that N is excluded, that A is read-only, that E is marked dangling with a reason that names the invalid node line, and that B is writable.
3. Fix N's line outside the API; after detection, assert that N is in the in-memory graph, that A is writable, and that E is active.

### AC-005 (Test): An edge line with a local failure stays an invalid line when its node returns

An edge line that references N and also has a local failure (for example, it violates its type's schema) is an invalid line, not a dangling edge: it stays excluded and its shard read-only after N is restored.

#### Test Steps

1. Prepare node N in shard A, a valid edge E1 referencing N in shard B, and an edge line E2 referencing N in shard C that violates its type's schema.
2. Remove N's line outside the API, then restore it; wait for detection after each change.
3. Assert that E1 is active, that E2 is excluded and reported as an invalid line, and that C is read-only while B is writable.

### AC-006 (Test): An API rewrite keeps a dangling edge line unchanged; the API cannot create or update a dangling edge, but can delete it

#### Test Steps

1. With E1 dangling (AC-001 step 2), record the line of E1 in B; update another entity in B through the core library; assert that the line of E1 in B is byte-identical to before.
2. Try to update an attribute of E1 through the core library; assert that it is rejected with an error that names the missing endpoint (REQ c7f59a15-31f8-4f10-adc4-becd73deb675).
3. Delete E1 through the core library; assert that it succeeds and that E1's line is gone from B.
4. Delete M through the core library; assert that the cascade also deletes the dangling edge E2 (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).

### AC-007 (Test): The optional SQL query index carries the dangling flag

With the SQL query index enabled and filled, the row of a dangling edge stays in `edges` with `dangling` set, and the flag follows the status.

#### Test Steps

1. Repeat AC-001 and AC-002 with the SQL query index enabled.
2. After AC-001 step 2, assert that a read-only SQL query returns the rows of E1 and E2 with `dangling` set and no row of N in `nodes`.
3. After AC-002 step 2, assert that the rows of E1 and E2 have `dangling` cleared and that N's row is back.

### AC-008 (Test): Readers see the re-evaluation of a whole reload or nothing

A query that runs while a node shard is reloaded never sees N absent while some of its edges are still active, or N present while some of its edges are still dangling.

#### Test Steps

1. Prepare node N with 1 000 edges to other nodes, spread over many edge shards, and enable the write-path trace with entries for API writes and shard reloads (VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1).
2. While eight reader threads count the active edges of N, read N, and run neighbour queries from the other ends of N's edges in a loop, remove N's line outside the API, wait for detection, then restore it.
3. Assert that every read saw either N with all 1 000 edges active or N absent with all 1 000 edges dangling, never a mix, and that the trace shows no API write and no other reload inside the reload of N's shard.

### AC-009 (Inspection): Dangling status is a flag on loaded edges, evaluated on load and on node-shard reloads

Source inspection confirms that an edge whose endpoints do not resolve or are not allowed is loaded as an object with a dangling flag (not excluded), that the flag is evaluated when the edge line is loaded and re-evaluated for the edges of every changed node as part of a node-shard reload under the single write lock, that traversals skip edges with the flag set, and that the flag does not mark the shard read-only.

## More Information

Deciding: owner decisions of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100, 168.110 and 169.100; option B). Related: REQ d20e1a61-7dad-4978-812b-53f35287acf4 and VCR 414c04ff-838f-4680-9a34-2192f8d545ec (local failures, read-only shards), REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 and VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1 (single write lock, reloads), REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (SQL query index), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint constraints), REQ 2026f706-e8cd-42c7-be67-db7746c16374 (ids allocated by GraphMgr). Reasons are checked by what they name (the missing node, the invalid node line, the endpoint type), not by fixed strings.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-24 23:51:00.000+01:00 - Rewritten for dangling edges (FEAT feat-22-spec-followup, Task 169.100)

REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6 was rewritten (option B, owner decision of 2026-12-24): an edge with a missing or disallowed endpoint is a dangling edge, not an invalid line. All criteria rewritten: AC-001 to AC-004 for removal, restore, type change and invalid node line; AC-005 for an edge with its own local failure (third review G4); AC-006 for API rewrite, update, delete and cascade; AC-007 for the SQL flag; AC-008 with readers that count N's edges (third review S1); AC-009 inspection. Reasons are no longer quoted as fixed strings (third review I2).

### 2026-12-24 23:28:00.000+01:00 - Created

Created for the new REQ e3883e45 (FEAT feat-22-spec-followup, Task 168.120). AC-001 and AC-002 replace AC-008 of VCR 414c04ff (now without the API-create step, owner decision of 2026-12-24 on review finding E2); AC-003 to AC-007 cover the cases that the follow-up review found missing (G3).
