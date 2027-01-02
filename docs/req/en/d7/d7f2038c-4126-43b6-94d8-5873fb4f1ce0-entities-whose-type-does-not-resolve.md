---
classification: null
created: '2027-01-02T08:48:35.657+01:00'
id: d7f2038c-4126-43b6-94d8-5873fb4f1ce0
status: draft
type: req
updated: '2027-01-02T09:40:06.813+01:00'
version: 1.1.0
---

# Entities Whose Type Does Not Resolve

IF the type of a node or edge read from a shard line does not resolve to a loaded type definition, THEN GraphMgr shall still load the entity, keep its stored `type` string, mark it with the derived state `missingType`, and represent it as the latest version of the built-in `Node` or `Edge` of its kind with its core attributes only; shall reject every API update and every API delete of that entity, also as part of a cascade delete; shall not make its shard read-only because of it (the entity is read-only by itself) and shall write its line back unchanged; and shall allow a new edge to or from such a node only if the endpoint constraints of the new edge's type can be decided from the stored type string of the node and are satisfied by it.

## Description

A type no longer resolves when its definition was removed, renamed or moved, or when a version of it was dropped (DEC 5402a723-e5b3-470e-898a-cd19d35ca777; QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040 and 7.0070). GraphMgr keeps such entities visible, so that no data is lost and the user can repair the type set (provide the type again) or the data set (edit or remove the lines).

- Kind: a line in `nodes/` is a node, a line in `edges/` an edge. The latest version is the newest major version of `Node` or `Edge` that GraphMgr ships (DEC 5402a723-e5b3-470e-898a-cd19d35ca777). Its type-specific attributes are not shown.
- Invalid line: IF the built-in type cannot read the line, THEN the line is an invalid line and REQ d20e1a61-7dad-4978-812b-53f35287acf4 applies instead of this REQ.
- Read-only: the entity is read-only by itself, not its shard (REQ d20e1a61-7dad-4978-812b-53f35287acf4 is about shards with invalid lines). A cascade delete that would have to delete such an entity is rejected as a whole (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).
- Edges: an edge whose type does not resolve is treated as directed and is followed in traversals like any other edge (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56); it can still be dangling, and "cannot be deleted" takes precedence over the deletion of a dangling edge (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
- New edges: a node whose type does not resolve is an existing node (REQ c7f59a15-31f8-4f10-adc4-becd73deb675); IF the endpoint constraints of the new edge's type cannot be decided from its stored type string, THEN the edge creation is rejected (fail closed; REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816; how constraints are expressed in detail is open, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050).

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- data-model
- type-system
- node
- edge

## Source

Owner decisions of 2026-12-31, 2027-01-01 (review of PR #52) and 2027-01-02 (second review of PR #52) (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040; GitHub issue #51), recorded in DEC 5402a723-e5b3-470e-898a-cd19d35ca777.

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity

### Decisions

- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Other Artifacts

- QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: GraphMgr Type Definition and Evolution — Elicitation Q&A (2026-12-27/28)

## Notes

- 2027-01-02, owner decision (GitHub issue #51, second review of PR #52, finding 1): created. Reason: the rules for entities whose type does not resolve were spread over the Descriptions of REQ c7f59a15, dbf313a2, d20e1a61 and e3883e45 and DEC 5402a723-e5b3-470e-898a-cd19d35ca777, while REQ 2026f706-e8cd-42c7-be67-db7746c16374 said that all attributes are updatable in place; this REQ states them in one statement.
- 2027-01-02 (GitHub issue #51, narrow review of PR #52): statement clarified: "core attributes only"; the entity does not make its shard read-only (instead of "keeps the other entities of its shard writable", which contradicted REQ d20e1a61-7dad-4978-812b-53f35287acf4 when the shard also has an invalid line); a new edge needs constraints that can be decided and are satisfied. Source names the decision of 2027-01-02.
