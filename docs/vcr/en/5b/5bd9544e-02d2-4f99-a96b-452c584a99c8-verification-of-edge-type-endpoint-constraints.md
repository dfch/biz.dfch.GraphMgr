---
classification: null
created: '2026-12-22T18:47:37.932+01:00'
id: 5bd9544e-02d2-4f99-a96b-452c584a99c8
status: draft
type: vcr
updated: '2027-01-02T08:49:54.065+01:00'
version: 1.1.0
---

# Verification of Edge Type Endpoint Constraints

## Verifies

REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints

This record defines how the endpoint type constraints of edge types are verified: a proposed edge whose src or dst node has a type that the edge type's definition does not allow at that end is rejected, for edge types defined by a JSON Schema envelope and by a C# class; an edge type that declares no endpoint constraints allows any node types at both ends; an edge type that declares only one of `allowedSrcTypes` and `allowedDstTypes` allows any node type at the other end.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A JSON edge type rejects a src or dst node of a type it does not allow

For a JSON edge type whose envelope declares `allowedSrcTypes: [P]` and `allowedDstTypes: [Q]`, an edge from a P node to a Q node is accepted; an edge whose src is not of type P, or whose dst is not of type Q, is rejected with an error that names the end and the type, and no shard file changes.

#### Test Steps

1. Define node types P and Q and the JSON edge type E with the envelope above; start GraphMgr.
2. Create nodes p (type P) and q (type Q).
3. Create E from p to q; assert that it is accepted.
4. Record the bytes of all shard files; attempt E from q to q and E from p to p.
5. Assert that both are rejected, that the errors name the src end and the dst end with the offending type, and that all shard files are byte-identical to step 4.

### AC-002 (Test): A C# edge type rejects a src or dst node of a type it does not allow

The same behaviour holds for a C# edge type that declares its allowed src and dst node types with attributes on its class.

#### Test Steps

1. Load a C# edge type F with attributes that allow src type P and dst type Q (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff).
2. Repeat steps 2 to 5 of AC-001 with F.

### AC-003 (Test): The constraint check is separate from the existence check

A rejection for a disallowed type happens although both endpoints exist, and its error differs from the error for a missing endpoint (REQ c7f59a15-31f8-4f10-adc4-becd73deb675).

#### Test Steps

1. Attempt E from q to q (both exist) and E from p to a missing id.
2. Assert that both are rejected with different error codes.

### AC-004 (Test): An edge type without declared endpoint constraints allows any node types at both ends

A JSON edge type whose envelope declares neither `allowedSrcTypes` nor `allowedDstTypes`, and a C# edge type without endpoint attributes, accept edges between nodes of any types, in both directions and from a node to itself.

#### Test Steps

1. Define node types P and Q, the JSON edge type U without endpoint constraints, and the C# edge type V without endpoint attributes; start GraphMgr.
2. Create nodes p (type P) and q (type Q).
3. For U and for V, create edges p to q, q to p, p to p and q to q.
4. Assert that all eight edges are accepted and stored.

### AC-005 (Test): An edge type that constrains only one end allows any node type at the other end

A JSON edge type whose envelope declares only `allowedSrcTypes: [P]` accepts any dst node type and rejects a src node not of type P; a JSON edge type whose envelope declares only `allowedDstTypes: [Q]` accepts any src node type and rejects a dst node not of type Q; the same holds for C# edge types with only one endpoint attribute.

#### Test Steps

1. Define node types P, Q and R, the JSON edge types S (only `allowedSrcTypes: [P]`) and D (only `allowedDstTypes: [Q]`), and the C# edge types SC and DC with the same single constraints as attributes; start GraphMgr.
2. Create nodes p (type P), q (type Q) and r (type R).
3. For S and SC, create edges p to p, p to q and p to r; assert that all are accepted. Attempt r to p; assert that it is rejected with an error that names the src end and that no shard file changed.
4. For D and DC, create edges p to q, q to q and r to q; assert that all are accepted. Attempt p to r; assert that it is rejected with an error that names the dst end and that no shard file changed.

### AC-006 (Test): Constraints for a node whose type does not resolve are checked against its stored type string

For a node whose type does not resolve, the endpoint check uses its stored type string; a constraint that cannot be decided from the type string rejects the edge creation (fail closed; DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

#### Test Steps

1. Create a node n1 of a custom node type N and a node n2 of the built-in `Node`; stop GraphMgr, remove the definition of N, and start GraphMgr again.
2. Define an edge type C whose `allowedDstTypes` holds the stored type string of N, and an edge type X whose `allowedDstTypes` holds another type string; create an edge of C and an edge of X from n2 to n1.
3. Assert that the edge of C is created and that the edge of X is rejected because the type of n1 is not allowed at `dst`.
4. When QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050 allows constraints that cannot be decided from a type string alone, add a step: such an edge to n1 is rejected.

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON envelope with `allowedSrcTypes` and `allowedDstTypes`, C# attributes; owner decision K4 of 2026-12-21). Related REQs: REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56, REQ 2026f706-e8cd-42c7-be67-db7746c16374 (node type immutable, so a constraint keeps holding), REQ d20e1a61-7dad-4978-812b-53f35287acf4 (an edge line that violates its constraints is a dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), verified in VCR 657d0942-365a-4472-bc77-a110b5949ac0 (AC-003 and AC-012)). Endpoint constraints are opt-in: an edge type without declared constraints allows any node types at both ends (AC-004). A type that declares only one of the two lists leaves the other end unconstrained (owner decision of 2026-12-22; AC-005).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:49:39.497+01:00 - Node whose type does not resolve (GitHub issue #51)

New AC-006: the endpoint check for a node whose type does not resolve uses its stored type string and fails closed (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

### 2026-12-25 00:27:00.000+01:00 - Out-of-band violations are dangling edges (FEAT feat-22-spec-followup, Task 161.140)

An edge line that violates its endpoint constraints in a shard file is a dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), no longer an invalid line; `## More Information` now points to VCR 657d0942-365a-4472-bc77-a110b5949ac0 instead of VCR 414c04ff (fourth review E1). The criteria of this record test the write-time check and are unchanged.

### 2026-12-22 20:54:03.814+01:00 - One-sided endpoint constraints (FEAT feat-4-spike-cmp, Task 135.130)

Updated for the extended statement of REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (owner decision of 2026-12-22): an edge type that declares only one of `allowedSrcTypes` and `allowedDstTypes` allows any node type at the other end. New AC-005 tests this for JSON and C# edge types; the note that the case is not tested is replaced.

### 2026-12-22 19:04:14.992+01:00 - Unconstrained edge types (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

Updated for the extended statement of REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (owner decision of 2026-12-22): an edge type that declares no endpoint constraints allows any node types at both ends. New AC-004 tests this for a JSON and a C# edge type; the note that the case is not tested is replaced.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
