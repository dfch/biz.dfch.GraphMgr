---
classification: null
created: '2026-12-31T11:40:26.753+01:00'
id: 90cf375e-6c62-4a48-a4b5-42b09bd97329
status: draft
type: req
updated: '2026-12-31T18:27:27.795+01:00'
version: 1.1.0
---

# List Changes and Conditional Writes

GraphMgr shall let a caller replace a list attribute of an entity or add and remove single values, shall apply an add or a remove to the list as stored under the write lock, shall reject a write that carries an ETag that does not match the stored entity, and shall not rewrite the line of an entity whose values a write does not change.

## Description

List changes (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0060):

- The rule holds for every list attribute: `labels`, `files` and every list attribute of a custom type. A list attribute of a JSON type is recognised by `type: array` in its JSON Schema, of a C# type by its property type.
- A caller can replace the whole list, or add or remove single values. GraphMgr applies an add or a remove to the list as it is stored at that moment, under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), so two callers that add different values do not lose one of them.
- Each list keeps its own rules: labels stay in canonical form (REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2). In `files`, an added URI goes to the end, the list holds no duplicates (ordinal comparison of the URI text), also after a replace of the whole list, where a duplicate is removed and its first occurrence keeps its place, adding a URI that is already in the list changes nothing, and removing a URI that is not in the list changes nothing and is not an error. A remove on a list of objects of a custom type compares JSON values.
- Operations that change many entities in one call (bulk operations) are not part of this requirement.

Conditional writes (QA 0f5ed941 1.0010):

- Every entity has an ETag, computed from its stored line and never stored (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21).
- An update, an add or remove on a list, and a delete may carry an ETag. If it does not match the ETag of the stored entity, GraphMgr rejects the write and changes nothing.
- A write without an ETag is accepted; the last write wins.

Writes that change no value (QA 0f5ed941 5.0010):

- GraphMgr first checks the ETag, if the write carries one. Then, if the write does not change any value of the entity, GraphMgr does not rewrite its line, even when the stored line is not in canonical form; `updated` and the ETag stay the same.

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- data-model
- write-path
- concurrency

## Source

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, owner answers of 2026-12-28 to 2026-12-31 (questions 1.0010, 1.0060, 5.0010) and "Decisions in force (as of 2026-12-31)"; FEAT feat-48-node-edge-spec, Task 120.110.

## Related Artifacts

### Requirements

- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite

### Decisions

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

### Other Artifacts

- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## More Information

The ETag answers the lost-update part of GitHub issue #35 for all attributes: a client that sends the ETag it read cannot overwrite a change it has not seen.

## Notes

- 2026-12-31, FEAT feat-48-node-edge-spec (Task 120.110): created from QA 0f5ed941 "Decisions in force (as of 2026-12-31)".
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 150.110), final review finding B4: Description: duplicates in `files` are removed also on a replace of the whole list, and the first occurrence keeps its place (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0060, owner answer of 2026-12-30).
