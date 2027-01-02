---
classification: null
created: '2027-01-02T08:48:57.108+01:00'
id: aff995d3-e9ca-411f-8090-d7900c5097f1
status: draft
type: vcr
updated: '2027-01-02T08:49:07.377+01:00'
version: 1.1.0
---

# Verification of Entities Whose Type Does Not Resolve

## Verifies

REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0: Entities Whose Type Does Not Resolve

This record defines how it is verified that an entity whose type does not resolve is loaded with its stored type string, marked `missingType` and represented as the built-in `Node` or `Edge`; that it can be neither updated nor deleted, also not through a cascade; that its shard stays writable and its line is written back unchanged; that a line the built-in type cannot read is an invalid line; and that a new edge to or from such a node is created only when its endpoint constraints can be decided.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): The entity is loaded, keeps its type string and is marked

A node and an edge whose types no longer resolve are loaded as `Node` and `Edge` with their core attributes, keep their stored type strings, and are marked `missingType`.

#### Test Steps

1. Define a custom node type N with an attribute `host` and a custom edge type E; create node n1 of type N, node n2 of the built-in `Node`, and edge e1 of type E from n1 to n2. Record the bytes of all shard files.
2. Stop GraphMgr, remove the definitions of N and E, and start GraphMgr again.
3. Read n1 and e1; assert that they are represented as `Node` and `Edge`, that their `type` is the stored type string of N and E, that they are marked `missingType`, that their core attributes are those of the lines, and that `host` is not shown.
4. Assert that all shard files are byte-identical to step 1.

### AC-002 (Test): Updates and deletes are rejected, the shard stays writable

An API update and an API delete of such an entity are rejected, and no shard file changes; other entities of the same shard can still be written, and the line of the entity is written back unchanged.

#### Test Steps

1. With the state of AC-001, record the bytes of all shard files.
2. Attempt to update the name of n1 and of e1, and to delete e1 and n1; assert that each attempt is rejected with an error that names the entity and that all shard files are byte-identical to step 1.
3. Create, in the shard of n1, a new node (retry with new ids until one falls into that shard) and update it; assert that both writes succeed and that the line of n1 in that shard is byte-identical to step 1.
4. Delete n2; assert that the cascade delete is rejected as a whole because it would have to delete e1, and that all shard files are byte-identical to the state after step 3.

### AC-003 (Test): A line that the built-in type cannot read is an invalid line

IF the built-in `Node` or `Edge` cannot read the line of an entity whose type does not resolve, THEN the line is an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4): the entity is not loaded and its shard is read-only.

#### Test Steps

1. With the state of AC-001, stop GraphMgr and change the line of n1 outside the API so that its `name` is missing; start GraphMgr.
2. Assert that n1 is reported as an invalid line, cannot be read, and that an API write into its shard is rejected because the shard is read-only.

### AC-004 (Test): New edges to or from such a node

An edge to or from a node whose type does not resolve is created when the endpoint constraints of its type can be decided from the stored type string, and rejected otherwise.

#### Test Steps

1. With the state of AC-001, create an edge of the built-in `Edge` type (no endpoint constraints) from n2 to n1; assert that it is created.
2. Define an edge type C whose `allowedDstTypes` holds the stored type string of N; create an edge of C from n2 to n1; assert that it is created.
3. Define an edge type X whose `allowedDstTypes` holds a type string other than that of N; create an edge of X from n2 to n1; assert that it is rejected because the type is not allowed.
4. When QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050 allows constraints that cannot be decided from a type string alone (for example "any subtype of"), add a step: such an edge to n1 is rejected (fail closed).

### AC-005 (Test): The way out

After the type set is fixed, the entities are ordinary entities again.

#### Test Steps

1. With the state of AC-001, stop GraphMgr, restore the definitions of N and E, and start GraphMgr.
2. Assert that n1 and e1 are no longer marked `missingType`, that n1 shows `host`, and that n1 can be updated and deleted.

## Related Artifacts

### Requirements

- REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0: Entities Whose Type Does Not Resolve
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints

### Decisions

- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:48:57.108+01:00 - Created

Created for the new REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0 (GitHub issue #51, second review of PR #52).
