---
classification: null
created: '2026-10-13T04:09:43.019+02:00'
id: 7875b04d-3141-4c52-a613-78c4dcf952ed
status: draft
type: req
updated: '2026-12-23T13:26:34.160+01:00'
version: 1.0.0
---

# Type Extension without Code Deployment

WHEN a new node or edge type is introduced, GraphMgr shall enable that type by adding a JSON Schema file under the schemas directory, without requiring deployment of new code.

## Description

Type schemas are data-driven JSON Schema files (schemas/node/ and schemas/edge/), validated generically. Adding a stereotype is a configuration change, not a code change, which is what keeps the graph model generic and extensible. At start GraphMgr generates an in-memory class for each JSON type and validates its entities against the schema (REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b). A type can instead be defined as a C# class when it needs behaviour, never both ways for one type (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d); this requirement concerns the JSON types.

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

10

## Tags

- data-model
- extensibility

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 3.2); DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b.

## Related Artifacts

### Requirements

- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): kept; description changed. Reason: the statement still holds for JSON types; the description now states that JSON types become in-memory generated classes and that C# types are the alternative for types with behaviour. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (draft, awaiting owner acceptance), which refines DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b.
