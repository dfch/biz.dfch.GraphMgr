---
classification: null
created: '2026-12-22T19:07:52.805+01:00'
id: 05aaee87-40b0-4d7e-b572-67337dbd2aaf
status: draft
type: vcr
updated: '2026-12-22T20:55:21.296+01:00'
version: 1.0.0
---

# Verification of Edge as First-Class Stored Entity

## Verifies

REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity

This record defines how it is verified that GraphMgr stores each edge as a typed entity of its own, separate from nodes, with the additional core attributes src, dst and directed (directed defaults to true when omitted), and that src and dst cannot be changed after the edge is created.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): An edge is stored as its own typed entity in an edge shard

An edge created through the core library is one line of an edge shard file with the common core attributes, src, dst, directed and its type-specific attributes; it is returned with all of them.

#### Test Steps

1. Define node type P and a JSON edge type E with two type-specific attributes (`label`, `weight`); start GraphMgr.
2. Create nodes p1 and p2 and an edge of type E from p1 to p2 with `directed` true, a label and a weight.
3. Assert that exactly one line of `edges/<id[0:3]>.jsonl` holds the edge with the common core attributes (REQ 2026f706-e8cd-42c7-be67-db7746c16374), src = p1, dst = p2, directed = true, label and weight, and that a read through the core library returns the same values.

### AC-002 (Test): Edges are separate from nodes

Creating, updating and deleting an edge changes no node shard, and no node line holds a reference to an edge.

#### Test Steps

1. Record the bytes of all files under `nodes/`.
2. Create an edge between two existing nodes, update its label, and delete it without a cascade.
3. Assert that all files under `nodes/` are byte-identical to step 1 after each step.
4. Assert that no node line in the data directory contains the id of any edge.

### AC-003 (Test): src, dst and directed are core attributes of every edge type

src, dst and directed are present on edges of every type, including a JSON edge type whose schema does not declare them and a C# edge type whose class does not declare them; both values of directed are kept.

#### Test Steps

1. Define a JSON edge type and a C# edge type that declare neither src, dst nor directed.
2. Create one edge of each type with `directed` true and one with `directed` false.
3. Assert that all four are accepted and return src, dst and the given value of directed.
4. Attempt to create an edge without src and one without dst; assert that both are rejected and nothing is written.

### AC-004 (Test): src and dst are immutable

An update that changes src or dst is rejected and the stored edge is unchanged; an edge is reconnected by deleting it and creating a new edge.

#### Test Steps

1. Create nodes p1, p2 and p3 and an edge e from p1 to p2; record the bytes of the shard of e.
2. Submit an update of e with dst = p3, one with src = p3, and one that changes both.
3. Assert that each update is rejected and that the shard of e is byte-identical to step 1.
4. Delete e and create an edge of the same type from p1 to p3; assert that it is accepted with a new id.

### AC-005 (Test): directed defaults to true

An edge created without directed is stored and returned with directed = true, for a JSON and a C# edge type; an edge created with directed = false keeps false.

#### Test Steps

1. Define a JSON edge type and a C# edge type; create nodes p1 and p2.
2. For each edge type, create an edge from p1 to p2 without directed, and one with directed = false.
3. Assert that the shard lines and the reads through the core library hold directed = true for the edges created without directed, and directed = false for the others.

## More Information

Deciding DECs: DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (edges are first-class stored entities), DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (one edge is one line of an edge shard, sharded by its own id), DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON or C# type definitions). Related REQs: REQ 2026f706-e8cd-42c7-be67-db7746c16374 (common core; VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279), REQ c7f59a15-31f8-4f10-adc4-becd73deb675 (src and dst must exist; VCR 777faed9-1c04-464d-8f07-2fb8dbdc6855), REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (allowed endpoint types; VCR 5bd9544e-02d2-4f99-a96b-452c584a99c8), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (shard layout; VCR 36719e74-8826-423c-9fb8-eb6500ed3188).

directed defaults to true when a caller omits it (owner decision of 2026-12-22; AC-005). Whether directed may be changed by an update is governed by REQ 2026f706-e8cd-42c7-be67-db7746c16374 (all attributes other than id, type and created are updatable) and is not tested here. The REQ has no performance figure; single-write times are verified against T3 in VCR 36719e74-8826-423c-9fb8-eb6500ed3188.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 20:54:03.814+01:00 - Default of directed (FEAT feat-4-spike-cmp, Task 135.130)

Updated for the extended statement of REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (owner decision of 2026-12-22): directed defaults to true when omitted. New AC-005 tests the default for a JSON and a C# edge type; the note that the default is not tested is replaced.

### 2026-12-22 19:07:01.834+01:00 - Created

Created for REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 by owner decision of 2026-12-22: every non-superseded REQ gets a VCR (FEAT feat-4-spike-cmp, Task 135.120 follow-up).
