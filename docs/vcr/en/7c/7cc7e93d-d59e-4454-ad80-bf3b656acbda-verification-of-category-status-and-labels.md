---
classification: null
created: '2026-12-31T11:42:06.059+01:00'
id: 7cc7e93d-d59e-4454-ad80-bf3b656acbda
status: draft
type: vcr
updated: '2027-01-01T09:00:13.100+01:00'
version: 1.1.0
---

# Verification of Category, Status and Labels

## Verifies

REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels

This record defines how it is verified that every node and edge has exactly one category, exactly one status and zero or more labels, that a write accepts only a built-in or configured category and only a status its type allows, and that categories and statuses are stored in their built-in, configured or declared spelling and labels in canonical form.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Defaults

A node and an edge created without category, status and labels have the category `none`, the status `""` and no labels.

#### Test Steps

1. Start GraphMgr with no category configuration; create a node and an edge without category, status and labels.
2. Assert that both are read back with category `none`, status `""` and an empty list of labels.

### AC-002 (Test): Only built-in or configured categories, stored in their spelling

#### Test Steps

1. Configure the category `Infra`; start GraphMgr.
2. Create a node with the category ` infra `; assert that it is stored and read back as `Infra`.
3. Create a node with the category `system`; assert that it is accepted.
4. Create a node with the category `unknown`; assert that the write is rejected and no shard changes.

### AC-003 (Test): A category defined twice stops start-up

#### Test Steps

1. Configure the categories `Infra` and `infra`; start GraphMgr; assert that start-up stops with an error naming the duplicate.
2. Configure the category `System`; start GraphMgr; assert that start-up stops, because `system` is built in.

### AC-004 (Test): Unknown and empty stored categories

#### Test Steps

1. Write a node line by hand with the category `legacy`, which is not configured; start GraphMgr.
2. Assert that the node is loaded and read back with the category `legacy`, and that its shard stays writable.
3. Update the node's name without changing its category; assert that the write is accepted and the category stays `legacy`.
4. Write a node line by hand with `"category":""`; reload; assert that the line is an invalid line and its shard is read-only (REQ d20e1a61-7dad-4978-812b-53f35287acf4).

### AC-005 (Test): Status: free text or declared per type

#### Test Steps

1. Define a node type A without declared statuses and a C# node type B that declares `Open` and `Closed`, and a C# type C that derives from B without declaring statuses.
2. Create entities of A with the statuses `anything` and ` x `; assert that both are accepted and that the second is stored as `x`.
3. Create entities of B with ` open ` and with `""`; assert that both are accepted and stored as `Open` and `""`.
4. Create an entity of B with `Done`; assert that the write is rejected.
5. Create an entity of C with `Closed`; assert that it is accepted, and with `Done`, that it is rejected.
6. Write a line of type B with the status `Legacy` by hand; reload; assert that it is read back as `Legacy` and that an update of its name is accepted.

### AC-006 (Test): Labels in canonical form

#### Test Steps

1. Create a node with the labels ` B`, `b`, `a` and `Cafe` followed by U+0301 (a combining acute accent).
2. Assert that the labels are stored and read back as `a`, `b`, `café` (U+00E9), in this order.
3. Create a node with an empty label and one with a label of white space only; assert that both writes are rejected.

### AC-007 (Test): Text rules

#### Test Steps

1. For a configured category, a status and a label of exactly 4 096 Unicode code points (also one made of 4 096 emoji), assert that the write is accepted.
2. For each of them with 4 097 code points after trimming, assert that the write is rejected.
3. For each of them with a lone UTF-16 surrogate, assert that the write is rejected.

### AC-008 (Test): Declared statuses of JSON types and of C# subtypes

#### Test Steps

1. Define a JSON node type whose envelope declares the statuses `Draft` and `Final`; create entities with `draft` and with `Other`; assert that the first is stored as `Draft` and the second is rejected.
2. Define a C# type D that derives from B (AC-005) and declares its own statuses `New` and `Old`; assert that `New` is accepted and `Open`, which only B declares, is rejected.

### AC-009 (Test): A slash in a category is an ordinary character

#### Test Steps

1. Configure the categories `infrastructure/compute` and `infrastructure`.
2. Create nodes with each; assert that both are accepted and stored unchanged, and that no rule treats `infrastructure/compute` as a child of `infrastructure`.

## Related Artifacts

### Requirements

- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation

### Decisions

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces

### Other Artifacts

- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-01 08:59:51.906+01:00 - Superseded DEC (GitHub issue #51)

Related Artifacts cite DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105. The acceptance criteria are unchanged.

### 2026-12-31 18:27:00.733+01:00 - Review follow-up (FEAT feat-48-node-edge-spec (Task 150.110))

Final review findings B8 and B11: AC-005 step 2 tests that the status of a type without declared statuses is trimmed; new AC-008 tests declared statuses of JSON types and of C# subtypes that declare their own; new AC-009 tests `/` in a category.

### 2026-12-31 11:42:06.059+01:00 - Created

Created for REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2 (FEAT feat-48-node-edge-spec, Task 120.100).
