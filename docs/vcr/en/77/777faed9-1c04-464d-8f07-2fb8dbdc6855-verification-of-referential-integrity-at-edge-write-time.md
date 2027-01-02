---
classification: null
created: '2026-10-13T04:17:55.078+02:00'
id: 777faed9-1c04-464d-8f07-2fb8dbdc6855
status: draft
type: vcr
updated: '2027-01-02T08:49:53.769+01:00'
version: 1.1.0
---

# Verification of Referential Integrity at Edge Write Time

## Verifies

REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time

This record defines how the write-time referential-integrity guarantee is verified: an edge whose src or dst does not resolve to an existing node is rejected, and nothing is written; an edge whose src and dst both resolve is written. Because edges are first-class entities (not inline tags), this check is possible at write time and must hold for both endpoint directions.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Edge creation with a nonexistent dst is rejected

The core library rejects a proposed edge whose dst does not resolve to an existing node; no shard file changes and the in-memory graph holds no such edge.

#### Test Steps

1. Start GraphMgr on an empty data directory.
2. Create node A through the core library.
3. Record the bytes of every file under `edges/` (none may exist yet).
4. Attempt to create an edge of a valid type with src = A and dst = a lowercase UUID that names no node.
5. Assert that the write is rejected with a structured error that names the missing endpoint, and that GraphMgr keeps serving requests.
6. Assert that the files under `edges/` are unchanged from step 3 and that the edge cannot be read.

### AC-002 (Test): Edge creation with a nonexistent src is rejected

The same rejection applies to the src endpoint, confirming both directions are resolved.

#### Test Steps

1. Create node B through the core library.
2. Attempt to create an edge with src = a UUID that names no node and dst = B.
3. Assert that the write is rejected with a structured error and that no file under `edges/` changed.

### AC-003 (Test): A node that was deleted or excluded does not resolve

A node that was deleted through the API, or whose line is excluded as invalid (REQ d20e1a61-7dad-4978-812b-53f35287acf4), is not an existing node for this check.

#### Test Steps

1. Create node C and delete it through the core library; attempt to create an edge with dst = C; assert rejection.
2. Write a schema-invalid line for node D into a shard outside the API; after detection, attempt to create an edge with dst = D; assert rejection.

### AC-004 (Test): A valid edge is written to the shard of its own id

A proposed edge whose src and dst both resolve is accepted and written as one line to `edges/<first three characters of the edge id>.jsonl`; no other shard changes.

#### Test Steps

1. Create nodes A and B through the core library.
2. Record the bytes of all shard files.
3. Create an edge with src = A and dst = B.
4. Assert that exactly one shard file changed, that it is `edges/<prefix>.jsonl` with the prefix of the edge's own id, and that it holds exactly one new line with that id.

### AC-005 (Inspection): The core library resolves both endpoints before it rewrites a shard

Source inspection confirms that src and dst are resolved against the in-memory graph before the edge shard is rewritten, in the single write path of the core library (REQ 1676df3d-7581-406f-8367-df24cb780bb6), and that the REST and MCP wrappers neither skip nor repeat this check.

### AC-006 (Test): A node whose type does not resolve is an existing node

An edge to or from a node whose type does not resolve is created, because that node exists (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

#### Test Steps

1. Create a node n1 of a custom node type N and a node n2 of the built-in `Node`; stop GraphMgr, remove the definition of N, and start GraphMgr again.
2. Create an edge of the built-in `Edge` type from n2 to n1 and one from n1 to n2; assert that both are created and can be read.

## More Information

Deciding DEC: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (first-class edges with referential integrity). Storage layout: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53). GraphMgr runs no git (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f, REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37). Related REQs: REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 (cascade delete keeps integrity on node delete), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint type constraints, verified in their own record).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:49:39.259+01:00 - Node whose type does not resolve (GitHub issue #51)

New AC-006: a node whose type does not resolve is an existing node, so an edge to or from it is created (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

### 2026-12-22 18:45:01.229+01:00 - Reviewed and updated (FEAT feat-4-spike-cmp, Task 135.120)

Reviewed against the accepted DECs; the REQ statement is unchanged (kept in the REQ walkthrough of 2026-12-21), but the criteria contradicted the new design and were updated: the git commit checks are removed (GraphMgr runs no git, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f), the "links directory" with one file per edge is replaced by the shard `edges/<prefix>.jsonl` (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), and "ABI" is replaced by the core library. New AC-003 for deleted and excluded nodes. Coverage changed from partial to full.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the agreed architecture; coverage is none pending implementation.
