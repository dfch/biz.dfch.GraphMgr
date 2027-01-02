---
classification: null
created: '2026-12-22T19:07:52.805+01:00'
id: 05aaee87-40b0-4d7e-b572-67337dbd2aaf
status: draft
type: vcr
updated: '2027-01-02T09:41:33.747+01:00'
version: 1.1.0
---

# Verification of Edge as First-Class Stored Entity

## Verifies

REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity

This record defines how it is verified that GraphMgr stores each edge as a typed entity of its own, separate from nodes, with the additional core attributes src and dst, that src and dst cannot be changed after the edge is created, and that an edge is directed from src to dst unless its type is undirected.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): An edge is stored as its own typed entity in an edge shard

An edge created through the core library is one line of an edge shard file with the common core attributes, src, dst and its type-specific attributes; it is returned with all of them.

#### Test Steps

1. Define node type P and a JSON edge type E with two type-specific attributes (`label`, `weight`); start GraphMgr.
2. Create nodes p1 and p2 and an edge of type E from p1 to p2 with a label and a weight.
3. Assert that exactly one line of `edges/<id[0:3]>.jsonl` holds the edge with the common core attributes (REQ 2026f706-e8cd-42c7-be67-db7746c16374), src = p1, dst = p2, label and weight, and no key `directed`, and that a read through the core library returns the same values.

### AC-002 (Test): Edges are separate from nodes

Creating, updating and deleting an edge changes no node shard, and no node line holds a reference to an edge.

#### Test Steps

1. Record the bytes of all files under `nodes/`.
2. Create an edge between two existing nodes, update its label, and delete it without a cascade.
3. Assert that all files under `nodes/` are byte-identical to step 1 after each step.
4. Assert that no node line in the data directory contains the id of any edge.

### AC-003 (Test): src and dst are core attributes of every edge type

src and dst are present on edges of every type, including a JSON edge type whose schema does not declare them and a C# edge type whose class does not declare them.

#### Test Steps

1. Define a JSON edge type and a C# edge type that declare neither src nor dst.
2. Create one edge of each type.
3. Assert that both are accepted and return src and dst.
4. Attempt to create an edge without src and one without dst; assert that both are rejected and nothing is written.

### AC-004 (Test): src and dst are immutable

An update that changes src or dst is rejected and the stored edge is unchanged; an edge is reconnected by deleting it and creating a new edge.

#### Test Steps

1. Create nodes p1, p2 and p3 and an edge e from p1 to p2; record the bytes of the shard of e.
2. Submit an update of e with dst = p3, one with src = p3, and one that changes both.
3. Assert that each update is rejected and that the shard of e is byte-identical to step 1.
4. Delete e and create an edge of the same type from p1 to p3; assert that it is accepted with a new id.

### AC-005 (Test): Directed unless the type is undirected

An edge is directed from src to dst, unless its type is undirected: a C# type that implements `IUndirectedEdge` (also through its base type), or a JSON type whose envelope says so. An edge of a type that does not resolve is treated as directed.

#### Test Steps

1. Define a directed C# edge type D, a C# edge type U that implements `IUndirectedEdge`, a C# type U2 that derives from U, and an undirected JSON edge type J; create nodes p1, p2 and p3.
2. Create an edge of each type from p1 to p2.
3. Traverse from p2 following outgoing edges; assert that the edges of U, U2 and J are followed to p1, and the edge of D is not.
4. Define a further undirected C# edge type W without subtypes, create an edge of W from p1 to p2, stop GraphMgr, remove the definition of W, and start GraphMgr again; assert that the edge of W is loaded, keeps its stored type string, is marked `missingType`, and is now treated as directed: a traversal from p2 following outgoing edges no longer reaches p1 through it, and a traversal from p1 following outgoing edges reaches p2 through it (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).
5. Assert that no edge line holds the key `directed`.

### AC-006 (Test): Self-loops and parallel edges are allowed

#### Test Steps

1. Create an edge from p1 to p1; assert that it is accepted.
2. Create two edges of the same type from p1 to p2; assert that both are accepted with different ids.
3. Create edges of the undirected type U from p1 to p2 and from p2 to p1; assert that both are accepted as parallel edges.

## More Information

Deciding DECs: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (edges are first-class stored entities), DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (one edge is one line of an edge shard, sharded by its own id), DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON or C# type definitions). Related REQs: REQ 2026f706-e8cd-42c7-be67-db7746c16374 (common core; VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279), REQ c7f59a15-31f8-4f10-adc4-becd73deb675 (src and dst must exist; VCR 777faed9-1c04-464d-8f07-2fb8dbdc6855), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (allowed endpoint types; VCR 5bd9544e-02d2-4f99-a96b-452c584a99c8), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout; VCR 36719e74-8826-423c-9fb8-eb6500ed3188).

There is no `directed` attribute since 2026-12-31 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0100); AC-005 tests directedness through the edge type. The REQ has no performance figure; single-write times are verified against T3 in VCR 36719e74-8826-423c-9fb8-eb6500ed3188.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:41:12.749+01:00 - Citation (GitHub issue #51)

AC-005 step 4 cites REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0 (narrow review of PR #52).

### 2027-01-02 08:54:19.770+01:00 - Step 4 without a subtype (GitHub issue #51)

AC-005 step 4 uses its own undirected edge type W without subtypes, because removing U would also break U2, which derives from it (second review of PR #52).

### 2027-01-01 08:59:51.906+01:00 - Edge whose type does not resolve (GitHub issue #51)

AC-005, step 4: written now that QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040 is decided (DEC 5402a723-e5b3-470e-898a-cd19d35ca777): an edge whose type does not resolve is loaded, keeps its type string, is marked `missingType` and is treated as directed.

### 2026-12-31 18:27:00.733+01:00 - Missing-type step deferred (FEAT feat-48-node-edge-spec (Task 150.110))

Final review finding B7: AC-005 step 4 passed whether an edge of a missing type is excluded or loaded as directed, so it proved nothing; it is deferred until QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040 is decided.

### 2026-12-31 14:48:47.896+01:00 - No `directed` attribute (FEAT feat-48-node-edge-spec, Task 130.120)

Updated for the changed statement of REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0070, 1.0100): AC-001 and AC-003 no longer expect `directed`; AC-005 now tests that an edge is directed unless its type is undirected (marker interface, inheritance, JSON envelope, missing type); new AC-006 tests self-loops and parallel edges.

### 2026-12-22 20:54:03.814+01:00 - Default of directed (FEAT feat-4-spike-cmp, Task 135.130)

Updated for the extended statement of REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (owner decision of 2026-12-22): directed defaults to true when omitted. New AC-005 tests the default for a JSON and a C# edge type; the note that the default is not tested is replaced.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
