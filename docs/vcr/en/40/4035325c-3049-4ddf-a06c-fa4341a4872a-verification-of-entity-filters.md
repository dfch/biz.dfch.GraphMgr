---
classification: null
created: '2026-12-31T11:42:40.971+01:00'
id: 4035325c-3049-4ddf-a06c-fa4341a4872a
status: draft
type: vcr
updated: '2026-12-31T18:27:41.188+01:00'
version: 1.1.0
---

# Verification of Entity Filters

## Verifies

REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185: Entity Filters

This record defines how it is verified that nodes and edges can be filtered by labels, category, status, the edges of a node and the creation and update times, combined with the type filter, in list operations and in traversals, and that the in-memory index and the list of values in use stay in step with the data.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Labels any of and all of

#### Test Steps

1. Create nodes n1 with the labels `a`, `b`; n2 with `b`; n3 with none.
2. Filter "labels any of ` A`, `c`"; assert that only n1 is returned.
3. Filter "labels all of `a`, `b`"; assert that only n1 is returned; filter "all of `b`"; assert n1 and n2.

### AC-002 (Test): Category and status is and one of

#### Test Steps

1. Configure the category `Infra`; create nodes with the categories `Infra`, `none` and `system`, and with the statuses `open` and `""`.
2. Filter "category is `INFRA`"; assert that only the node with `Infra` is returned.
3. Filter "category one of `infra`, `system`" and "status is `OPEN`"; assert the matching nodes.

### AC-003 (Test): Edges of a node

#### Test Steps

1. Create nodes p, q, r, s and t; a directed edge of type `RunsOn` from p to q with the label `prod`; an edge of an undirected type `Connector` between q and r; and an edge from t to a node y, then delete y outside the API, so that the edge of t is dangling.
2. Filter "edges = 0"; assert that s and t are returned: s has no edge, and the only edge of t is dangling and is not counted.
3. Filter "edges(outgoing, type RunsOn) >= 1"; assert that only p is returned; filter "edges(incoming, type RunsOn) >= 1"; assert that only q is returned; filter "edges(incoming, type one of RunsOn, Connector) >= 1"; assert that q and r are returned.
4. Filter "edges(outgoing) >= 1" and "edges(incoming) >= 1"; assert that q and r match both filters through the undirected connector, and that p matches only the outgoing filter.
5. Filter "edges(outgoing, edge filter labels any of `prod`) >= 1"; assert that only p is returned.

### AC-004 (Test): Creation and update times

#### Test Steps

1. Create nodes at known times (a controllable clock); update one of them later.
2. Filter "created before", "created after" and "updated between" absolute UTC times; assert the matching nodes.
3. Filter "updated within `P7D`" and "created more than `PT1H`" ago; assert the matching nodes, and that all entities of one query are compared with the same time.

### AC-005 (Test): Combination with the type filter

#### Test Steps

1. Create nodes of two types with the same label.
2. Filter by one type and the label; assert that only the nodes of that type are returned.

### AC-006 (Test): Filters in traversals

#### Test Steps

1. Create a path a → b → c of directed edges; give a and c the label `keep`, and b the label `skip`.
2. Traverse from a with the node filter "labels all of `keep`"; assert that b is not walked through, so c is not reached.

### AC-007 (Test): Index and values in use stay in step

#### Test Steps

1. Create nodes with labels and categories; list the values in use; assert each label and category with its number of entities.
2. Change a label, delete a node, and edit a line by hand to an unknown category; reload; assert that the filter results and the values in use reflect each change, and that the unknown category is listed.
3. Restart GraphMgr; assert the same filter results and values in use.

### AC-008 (Inspection): Representation in memory

The in-memory representation holds labels and categories as interned strings, the labels of an entity as an immutable sorted array, and one shared empty array for entities without labels. The memory per entity is measured at implementation against the budget that is still open (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 2.0010).

## Related Artifacts

### Requirements

- REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185: Entity Filters
- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels
- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges

### Other Artifacts

- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 18:27:00.733+01:00 - One of several edge types (FEAT feat-48-node-edge-spec (Task 150.110))

Final review finding B11: AC-003 step 3 also filters by one of several edge types.

### 2026-12-31 11:42:40.971+01:00 - Created

Created for REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185 (FEAT feat-48-node-edge-spec, Task 120.120).
