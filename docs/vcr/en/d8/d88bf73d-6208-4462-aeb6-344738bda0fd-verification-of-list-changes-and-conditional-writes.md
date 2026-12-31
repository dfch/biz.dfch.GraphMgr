---
classification: null
created: '2026-12-31T11:42:40.714+01:00'
id: d88bf73d-6208-4462-aeb6-344738bda0fd
status: draft
type: vcr
updated: '2026-12-31T18:27:26.792+01:00'
version: 1.1.0
---

# Verification of List Changes and Conditional Writes

## Verifies

REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329: List Changes and Conditional Writes

This record defines how it is verified that a caller can replace a list attribute or add and remove single values, that an add or a remove is applied to the list as stored, that a write with a mismatching ETag is rejected, and that a write that changes no value does not rewrite the entity's line.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Replace a whole list

#### Test Steps

1. Create a node with the labels `a` and `b`.
2. Replace its labels with `c`; assert that the node is read back with the labels `c` only.

### AC-002 (Test): Concurrent adds do not lose values

#### Test Steps

1. Create a node with the label `a`.
2. From two callers in parallel, add the label `b` and the label `c`, without an ETag.
3. Assert that the node ends with the labels `a`, `b` and `c`.

### AC-003 (Test): Rules of files

#### Test Steps

1. Create a node with the files `https://example.com/b` and `https://example.com/a`.
2. Add `https://example.com/c`; assert that it is the last entry.
3. Record the bytes of the node's shard; add `https://example.com/a` again; assert that the files are unchanged and the shard is byte-identical.
4. Remove `https://example.com/x`, which is not in the list; assert that no error is returned and the shard is byte-identical.
5. Replace the files with `u1`, `u2`, `u1` (absolute URIs); assert that they are stored as `u1`, `u2`.

### AC-004 (Test): List attributes of custom types

#### Test Steps

1. Define a JSON node type with an attribute of `type: array` of strings and one of objects, and a C# node type with a list property.
2. Add and remove single values on each list; assert that the stored lists change accordingly.
3. On the list of objects, remove an object given with the same JSON value but another property order; assert that it is removed.

### AC-005 (Test): Conditional writes with the ETag

#### Test Steps

1. Create a node; read it and record its ETag E1.
2. Update its name with E1; assert that the write is accepted and the node has a new ETag E2.
3. Update its name again with E1; assert that the write is rejected and the node is unchanged.
4. Add a label with E1 and delete the node with E1; assert that both are rejected.
5. Update its name without an ETag; assert that the write is accepted.

### AC-006 (Test): A write that changes no value does not rewrite the line

#### Test Steps

1. Write a valid but non-canonical node line by hand (other key order, white space); reload; record the bytes of its shard, its `updated` and its ETag.
2. Update the node with the values it already has; assert that the shard is byte-identical and `updated` and the ETag are unchanged.
3. Update the node with a changed name; assert that its line is now in canonical form and every other line of the shard is byte-identical.

### AC-007 (Test): ETag form and sensitivity

#### Test Steps

1. Create a node; read its ETag; assert that it is 16 lowercase or uppercase hexadecimal characters and equals the XXH3 64-bit hash of the UTF-8 bytes of the node's line without its line ending.
2. Convert the shard to CRLF line endings; reload; assert that the ETag is unchanged.
3. Change one character of the node's line by hand (for example the name); reload; assert that the ETag changed, and that a write with the old ETag is rejected.

## Related Artifacts

### Requirements

- REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329: List Changes and Conditional Writes
- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels

### Decisions

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges

### Other Artifacts

- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 18:27:00.733+01:00 - ETag form (FEAT feat-48-node-edge-spec (Task 150.110))

Final review finding B3: new AC-007 tests the ETag form (XXH3, 16 hexadecimal characters), that it does not depend on the line ending, and that it changes after a hand edit (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21).

### 2026-12-31 11:42:40.714+01:00 - Created

Created for REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329 (FEAT feat-48-node-edge-spec, Task 120.110).
