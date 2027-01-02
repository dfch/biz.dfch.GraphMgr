---
classification: null
created: '2026-12-24T23:27:57.402+01:00'
id: 657d0942-365a-4472-bc77-a110b5949ac0
status: draft
type: vcr
updated: '2027-01-02T08:49:54.249+01:00'
version: 1.1.0
---

# Verification of Dangling Edges

## Verifies

REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges

This record defines how dangling edges are verified: an otherwise valid edge whose `src` or `dst` does not resolve to a valid node, or whose endpoint node type is not allowed, stays in the in-memory graph with its line kept in its shard file (not changed or dropped because it is dangling), is marked and reported as dangling, is not followed by traversals, and does not make its shard read-only; it is active again as soon as the condition no longer holds; the dangling state is evaluated at start after all node shards are loaded, and re-evaluated as part of the reload of a node shard and of an exclusion by background validation; and an edge line with a local failure stays an invalid line. Data that must lie in particular shards is prepared outside the API before start, because ids cannot be chosen through the API (REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8).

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

### AC-006 (Test): An API rewrite keeps a dangling edge line unchanged; the API can update and delete a dangling edge, but not create one

#### Test Steps

1. With E1 dangling (AC-001 step 2), record the line of E1 in B; update another entity in B through the core library; assert that the line of E1 in B is byte-identical to before.
2. Update the name of E1 through the core library; assert that it succeeds, that E1 is still dangling, and that its line in B carries the new name. Try to create a new edge to the missing node N; assert that it is rejected with an error that names the missing endpoint (REQ c7f59a15-31f8-4f10-adc4-becd73deb675).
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
2. While eight reader threads run three kinds of single calls in a loop, remove N's line outside the API, wait for detection, then restore it: (a) a neighbour query from N; (b) the list of dangling edges, filtered on N; (c) a neighbour query from the other end of one of N's edges.
3. Assert for each single call: (a) returned either "N not found" or exactly 1 000 neighbours; (b) returned either 0 or 1 000 edges; (c) returned N as an existing neighbour, or did not follow the edge, never an edge to a missing N. Assert that the trace shows no API write and no other reload inside the reload of N's shard.

### AC-009 (Inspection): The dangling state is a flag on loaded edges, evaluated on load and on node-shard reloads

Source inspection confirms that an edge whose endpoints do not resolve or are not allowed is loaded as an object with a dangling flag (not excluded), that the flag is evaluated at start after all node shards are loaded and when the edge line is loaded, and re-evaluated for the edges of every changed node as part of a node-shard reload and of an exclusion by background validation, under the single write lock, that traversals skip edges with the flag set, and that the flag does not mark the shard read-only.

### AC-010 (Test): At start, the dangling state does not depend on the load order of the shards

#### Test Steps

1. Before start, prepare node N in shard A and 100 edges referencing N in many edge shards, plus edge E2 referencing a node that exists in no shard; arrange through the diagnostic test hook of the loader that the edge shards load before A.
2. Start GraphMgr and wait for ready.
3. Assert that the 100 edges of N are active, that E2 is dangling with a reason that names the missing node, and that no edge was reported dangling before ready.

### AC-011 (Test): An exclusion by background validation under P-c makes the node's edges dangling

#### Test Steps

1. Start GraphMgr with validation policy P-c on a data directory with node N, whose line violates its type's schema, and edge E referencing N in another shard; wait for ready.
2. Wait until the background validation reports completion.
3. Assert that N is excluded, that its shard is read-only, that E is dangling with a reason that names the invalid node line, and that the trace shows the exclusion inside the single write lock (VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1).

### AC-012 (Test): Every reason is reported when both ends fail

#### Test Steps

1. Prepare edge E whose `src` names a missing node and whose `dst` names a node of a type that E's edge type does not allow at `dst`.
2. Start GraphMgr; assert that E is dangling and that the report names both reasons, one for `src` and one for `dst`.

### AC-013 (Test): An edge line written outside the API with a missing endpoint is dangling

#### Test Steps

1. While GraphMgr runs, add to an edge shard outside the API a valid edge line whose `dst` names no existing node; wait for detection.
2. Assert that the edge is in the in-memory graph, marked dangling with a reason that names the missing node, and that its shard is writable.

### AC-014 (Test): Types that do not resolve and dangling edges

A node whose type does not resolve is a valid node for the dangling check. An edge whose own type does not resolve is followed in traversals, is dangling only when a node it references is missing or invalid, and can be neither updated nor deleted, also when it is dangling (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

#### Test Steps

1. Create nodes n1 of a custom node type N and n2, n3 of the built-in `Node`; create an edge e1 of a custom edge type E from n2 to n3 and an edge e2 of the built-in `Edge` from n2 to n1.
2. Stop GraphMgr, remove the definitions of N and E, and start GraphMgr again; assert that e2 is not dangling, that e1 is not dangling and is followed by a traversal from n2 to n3.
3. Remove the line of n3 outside the API and wait for detection; assert that e1 is dangling with the reason "missing node" at `dst`.
4. Attempt to update and to delete e1; assert that both are rejected and that no shard file changes.

## More Information

Deciding: owner decisions of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100, 168.110 and 169.100; option B). Related: REQ d20e1a61-7dad-4978-812b-53f35287acf4 and VCR 414c04ff-838f-4680-9a34-2192f8d545ec (local failures, read-only shards), REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 and VCR c1f00430-8325-4ba5-8f6e-2897ab28f6d1 (single write lock, reloads), REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (SQL query index), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint constraints), REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (ids allocated by GraphMgr), REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c (validation policy). Reasons are checked by what they name (the missing node, the invalid node line, the endpoint type), not by fixed strings.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:49:39.888+01:00 - Types that do not resolve (GitHub issue #51)

New AC-014: a node whose type does not resolve is a valid node; an edge whose type does not resolve is followed, is dangling only for a missing or invalid node, and can be neither updated nor deleted (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

### 2026-12-31 16:05:26.457+01:00 - Wording of the dangling state (FEAT feat-48-node-edge-spec (Task 140.100))

Wording only: "dangling status" becomes "dangling state" in Verifies and in the titles of AC-009 and AC-010; derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)). The criteria are unchanged.

### 2026-12-25 00:25:00.000+01:00 - Fourth review (FEAT feat-22-spec-followup, Task 161.110)

AC-006 step 2: an update of a dangling edge now succeeds and the edge stays dangling (owner decision of 2026-12-25, G3); creating an edge to a missing node is still rejected. AC-008: assertions per single call (I2). New: AC-010 status at start independent of the load order (G2), AC-011 exclusion by background validation under P-c (G1), AC-012 both reasons (I3), AC-013 edge line written outside the API (fourth review D6). Summary: prepared data outside the API (I1).

### 2026-12-24 23:51:00.000+01:00 - Rewritten for dangling edges (FEAT feat-22-spec-followup, Task 169.100)

REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6 was rewritten (option B, owner decision of 2026-12-24): an edge with a missing or disallowed endpoint is a dangling edge, not an invalid line. All criteria rewritten: AC-001 to AC-004 for removal, restore, type change and invalid node line; AC-005 for an edge with its own local failure (third review G4); AC-006 for API rewrite, update, delete and cascade; AC-007 for the SQL flag; AC-008 with readers that count N's edges (third review S1); AC-009 inspection. Reasons are no longer quoted as fixed strings (third review I2).

### 2026-12-24 23:28:00.000+01:00 - Created

Created for the new REQ e3883e45 (FEAT feat-22-spec-followup, Task 168.120). AC-001 and AC-002 replace AC-008 of VCR 414c04ff (now without the API-create step, owner decision of 2026-12-24 on review finding E2); AC-003 to AC-007 cover the cases that the follow-up review found missing (G3).
