---
classification: null
created: '2026-12-31T11:39:58.572+01:00'
id: 87690a56-57c3-49ca-a1c5-5d344e6bb7f2
status: draft
type: req
updated: '2027-01-01T08:59:15.851+01:00'
version: 1.1.0
---

# Category, Status and Labels

GraphMgr shall give every node and every edge exactly one category, exactly one status and zero or more labels, shall accept on a write only a category that is built in or configured and only a status that the entity's type allows, and shall store a category and a status in their built-in, configured or declared spelling and the labels in canonical form.

## Description

These three core attributes classify an entity (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, "Decisions in force"). They are part of every node and every edge (REQ 2026f706-e8cd-42c7-be67-db7746c16374); no type restricts the categories (QA 0f5ed941 1.0050).

Category (QA 0f5ed941 1.0020, 1.0040):

- Exactly one string; the default is `none`. The built-in categories are `none` and `system`; `system` has no special meaning.
- Further categories come from one JSON configuration that serves nodes and edges. A category defined twice, also when the two keys differ only in case, stops start-up; so does a configured category that differs from a built-in one only in case.
- A write accepts only a built-in or configured category. The input is trimmed and matched without regard to case, and the category is stored in its built-in or configured spelling.
- A category read from a stored line that is neither built in nor configured is kept and displayed as it is; the entity stays writable, and a write that keeps the category is accepted. A stored `"category":""` makes the line an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4).
- A `/` in a category is an ordinary character; there is no hierarchy of categories.

Status (QA 0f5ed941 1.0090):

- Exactly one string; the default is `""`. Every status is trimmed on write. Any status can follow any status, and GraphMgr attaches no behaviour to a status.
- A type may declare its statuses; then a write accepts only a declared status or `""`, the input is trimmed and matched without regard to case, and the status is stored in its declared spelling. A type that declares no statuses accepts any text; this holds for the built-in `Node` and `Edge`. A C# type inherits the declared statuses of its base type unless it declares its own; a JSON type declares its statuses in its envelope, and the name of that field is decided at implementation. A change of a type's declared statuses is a change of the type definition (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).
- A status read from a stored line that the type does not (or no longer) declare is kept and displayed as it is; the entity stays writable, and a write that keeps the status is accepted.

Labels (QA 0f5ed941 1.0030, 1.0040):

- Zero or more free-text strings defined by the user; there is no limit on their number.
- Canonical form: each label is trimmed, normalised to Unicode form C (NFC) and lowercased with the invariant culture; an empty label is rejected; duplicates are removed; the labels are stored in ordinal order.

Text rules for category, status and every label (QA 0f5ed941 1.0040): any character that UTF-8 can encode; a lone UTF-16 surrogate is rejected; at most 4 096 Unicode code points after trimming.

How these attributes are written to and omitted from a line is decided in DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21; how a list of labels is changed in REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329; how entities are filtered by them in REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185.

## Characteristics

1. Functional Suitability
2. Interaction Capability

## Level

SRS

## Priority

10

## Tags

- data-model
- node
- edge
- classification

## Source

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, owner answers of 2026-12-28 to 2026-12-31 (questions 1.0020, 1.0030, 1.0040, 1.0050, 1.0090) and "Decisions in force (as of 2026-12-31)"; FEAT feat-48-node-edge-spec, Task 120.100.

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329: List Changes and Conditional Writes
- REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185: Entity Filters

### Decisions

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Other Artifacts

- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

## Notes

- 2026-12-31, FEAT feat-48-node-edge-spec (Task 120.100): created from QA 0f5ed941 "Decisions in force (as of 2026-12-31)".
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 150.110), final review findings B8 and B12: Description: every status is trimmed, not only the status of a type with declared statuses; a configured category that differs from a built-in one only in case stops start-up.
- 2026-12-31 (GitHub issue #51): Description and Related Artifacts cite DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105. The statement is unchanged.
