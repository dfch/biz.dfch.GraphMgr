---
classification: null
created: '2026-12-31T11:40:57.243+01:00'
id: c4c66e5e-51d6-4e4e-92d2-9f460ac70185
status: draft
type: req
updated: '2026-12-31T11:40:57.243+01:00'
version: 1.1.0
---

# Entity Filters

GraphMgr shall let a caller filter nodes and edges by labels, category, status, the edges of a node, and the creation and update times, combined with the type filter, in list operations and in traversals.

## Description

Filters (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 4.0010):

- Labels: "any of" (the entity has at least one of the labels) and "all of" (it has all of them). The input is brought into the canonical form of stored labels (REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2), so the comparison is exact.
- Category and status: "is" and "one of", matched without regard to case.
- Edges of a node: the number of the node's edges compared with a number, optionally restricted to an edge type or to one of several edge types, to a direction (any; incoming, the node is `dst`; outgoing, the node is `src`), and to edges that match a filter of their own (for example their category or labels). An edge of an undirected type counts as incoming and as outgoing; a dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6) is not counted. A node with no edges (`edges = 0`) is an isolated node. The filter looks only at the node's own edges; a condition on the node at the other end is a traversal.
- Creation and update times: `created` and `updated` before, after or between absolute times (UTC, ISO 8601), and relative to the time of the query with an ISO 8601 duration (for example "updated within `P7D`"); the time of the query is taken once per query.
- Combination: all filters of a query and the type filter must hold (AND).
- Traversals (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa) use the same filter; a node or an edge that fails it is not walked through.
- Not part of this requirement: an exclusion filter ("none of"), which comes later; filters on date or duration attributes of custom types, which are queried through the optional SQL index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4).

Index and values in use (QA 0f5ed941 4.0010, 2.0010):

- GraphMgr keeps an in-memory inverted index from each label and each category to the entities that carry them, kept in step on every write and reload and rebuilt at start like the rest of the derived state (REQ 06f32855-c050-4fcd-8538-a3550ccff070).
- An operation lists the labels in use with the number of entities that carry each of them, and the categories with their numbers: the configured ones and the unknown ones found in stored lines.
- In memory, the values are interned strings, and the labels of an entity are an immutable sorted array, with one shared empty array for entities without labels. The memory budget per entity is open (QA 0f5ed941 2.0010).

The term "island" is kept free for a later query of separate connected components.

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

20

## Tags

- query
- filter
- index

## Source

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, owner answers of 2026-12-28 to 2026-12-31 (questions 2.0010, 4.0010) and "Decisions in force (as of 2026-12-31)"; FEAT feat-48-node-edge-spec, Task 120.120.

## Related Artifacts

### Requirements

- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels
- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Other Artifacts

- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## More Information

The query operations of the core library, the REST API and the MCP server as a whole are open (GitHub issue #27); this requirement fixes the filters that categories, statuses, labels, edges and timestamps need.

## Notes

- 2026-12-31, FEAT feat-48-node-edge-spec (Task 120.120): created from QA 0f5ed941 "Decisions in force (as of 2026-12-31)"; the owner decided on 2026-12-31 that the filters get their own REQ.
