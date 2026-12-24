---
classification: null
created: '2026-12-24T23:27:57.402+01:00'
id: 657d0942-365a-4472-bc77-a110b5949ac0
status: draft
type: vcr
updated: '2026-12-24T23:27:57.402+01:00'
version: 1.0.0
---

# Verification of Cross-Shard Edge Re-Validation on Node Change

## Verifies

REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Cross-Shard Edge Re-Validation on Node Change

This record defines how the cross-shard re-validation is verified: when the reload of a node shard removes, restores, changes or invalidates a node, every edge line in any shard that references the node is re-validated, including edge lines that are currently excluded; the in-memory graph, the optional SQL query index and the read-only status of the edge shards follow, without a change of the edge shard files; and the re-validation is part of the reload, under the single write lock, so that readers see the graph before or after the whole reload.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Removing a node by reload invalidates its edges in other shards

When a node line is removed outside the API, the edges that reference it, in shards other than the node's, become invalid lines and their shards read-only, although the edge shard files did not change.

#### Test Steps

1. Prepare node N in shard A and edges E1 and E2 that reference N, in shards B and C (both different from A); record the bytes of B and C.
2. Remove the line of N from A outside the API and wait for detection.
3. Assert that N, E1 and E2 are not in the in-memory graph, that E1 and E2 are reported with the reason "missing node", that API writes to B and to C are rejected with an error naming the shard, and that B and C are byte-identical to step 1.

### AC-002 (Test): Restoring the node by reload re-admits its edges and releases their shards

When the node line is restored outside the API, the excluded edges become valid again and each edge shard is released as soon as none of its lines is invalid.

#### Test Steps

1. Continue from AC-001; additionally write one unrelated invalid line into shard C outside the API.
2. Restore the line of N in A outside the API and wait for detection.
3. Assert that N, E1 and E2 are in the in-memory graph, that an API update of an entity in B succeeds, and that an API write to C is still rejected because of the unrelated invalid line.
4. Remove the unrelated invalid line from C outside the API; after detection, assert that an API update of an entity in C succeeds.

### AC-003 (Test): A node edited by hand so that its edges break endpoint constraints

When a node's line is edited outside the API so that its type is no longer allowed at an end of an edge type, the edges of that type that reference it become invalid; reverting the edit makes them valid again.

#### Test Steps

1. Prepare an edge type T that allows only node type P at `dst`, node N of type P in shard A, and edge E of type T with `dst` N in shard B.
2. Change the `type` of N in A outside the API to another node type Q (with a valid line for Q) and wait for detection.
3. Assert that E is excluded with the reason "endpoint constraint" and that B is read-only.
4. Change the type of N back to P outside the API; after detection, assert that E is in the in-memory graph and that B is writable.

### AC-004 (Test): A node line that becomes invalid invalidates its edges

When a node line becomes an invalid line (for example, it no longer parses), the node is excluded and its edges are treated as referencing a missing node; fixing the node line re-admits them.

#### Test Steps

1. Prepare node N in shard A and edge E referencing N in shard B.
2. Break the JSON of N's line outside the API; after detection, assert that N and E are excluded, that A and B are read-only, and that E is reported with the reason "missing node".
3. Fix N's line outside the API; after detection, assert that N and E are in the in-memory graph and that A and B are writable.

### AC-005 (Test): The optional SQL query index follows, also for shards that were not reloaded

With the SQL query index enabled and filled, the rows of edges excluded or re-admitted by the re-validation are removed or added, although only the node shard was reloaded.

#### Test Steps

1. Repeat AC-001 and AC-002 with the SQL query index enabled.
2. After AC-001 step 2, assert that a read-only SQL query over `edges` returns no row for E1 and E2 and that `nodes` has no row for N.
3. After AC-002 step 2, assert that the rows of N, E1 and E2 are present with their current values.

### AC-006 (Test): Readers see the whole reload or nothing, and no API write interleaves

A traversal that runs during the reload never sees a removed node's edges without the node, or the node without its re-admitted edges; no API write runs between the reload of the node shard and the end of the re-validation.

#### Test Steps

1. Prepare node N with 1 000 edges spread over many edge shards, and enable the write-path trace of the diagnostic interface.
2. While eight reader threads run neighbour queries from the other ends of N's edges in a loop, and four writer threads write to the same edge shards through the core library, remove N's line outside the API, wait for detection, then restore it.
3. Assert that no read returned an edge of N while N was absent, or N with only part of its edges, and that the trace shows no API write between the start of the reload of A and the end of the re-validation.

### AC-007 (Inspection): Re-validation uses the graph and an index of excluded edge lines, inside the reload

Source inspection confirms that the reload of a node shard looks up the affected edges both in the in-memory graph (valid edges) and in an index of excluded edge lines keyed by their `src` and `dst` ids, that this runs inside the reload under the single write lock, and that the shard release and the SQL row updates are part of the same step.

## More Information

Deciding: owner decision of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100 and 168.110). Related: REQ d20e1a61-7dad-4978-812b-53f35287acf4 and VCR 414c04ff-838f-4680-9a34-2192f8d545ec (per-line isolation and read-only shards), REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 (single writer lock), REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (SQL query index), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint constraints). API writes are not tested here: an API caller cannot choose a node id, type, `src` and `dst` are immutable, and an API node delete cascades (REQ 2026f706-e8cd-42c7-be67-db7746c16374, REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-24 23:28:00.000+01:00 - Created

Created for the new REQ e3883e45 (FEAT feat-22-spec-followup, Task 168.120). AC-001 and AC-002 replace AC-008 of VCR 414c04ff (now without the API-create step, owner decision of 2026-12-24 on review finding E2); AC-003 to AC-007 cover the cases that the follow-up review found missing (G3).
