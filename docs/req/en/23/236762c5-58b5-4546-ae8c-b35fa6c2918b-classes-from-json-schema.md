---
classification: null
created: '2026-12-21T15:50:21.738+01:00'
id: 236762c5-58b5-4546-ae8c-b35fa6c2918b
status: draft
type: req
updated: '2027-01-02T09:41:33.094+01:00'
version: 1.1.0
---

# Classes from JSON Schema

WHEN GraphMgr starts, it shall generate an in-memory class for each type defined by a JSON Schema, derived from the base that the type's envelope declares (a fixed version or the latest version of the built-in `Node` or `Edge`) and with init accessors only, and shall validate entities of that type against that schema; IF the envelope declares a namespace that starts with `Biz.Dfch.GraphMgr` or ends in a version segment, or a major version that is not an integer of at least 1, THEN GraphMgr shall refuse to start; IF the envelope declares a fixed base version that GraphMgr does not ship, THEN GraphMgr shall not load that type, so that its entities are entities whose type does not resolve (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

## Description

The class is generated with Reflection.Emit, without a compiler (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). The direction is JSON Schema to class, not C# class to JSON Schema; types with behaviour are C# types (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff). Schema constructs that have no C# mapping (for example `oneOf`, `patternProperties`) are kept as raw JSON in the generated class. Validation uses JsonSchema.Net (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), under the validation policy (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c). The memory per entity of the generated classes is checked at implementation start against the 340 to 470 bytes per entity of the perf spike objects (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 7.4).

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

10

## Tags

- type-system
- validation
- json-schema

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0: Entities Whose Type Does Not Resolve

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: JSON types become in-memory objects of generated classes (owner: JSON to class, not C# to JSON). Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2027-01-02 (GitHub issue #51, second review of PR #52): statement changed: the envelope rules of DEC 5402a723-e5b3-470e-898a-cd19d35ca777 are stated here: the base version (fixed or latest), init accessors only (DEC ad34e8d1-ba76-4176-affc-31f843d94961), the namespace must not start with `Biz.Dfch.GraphMgr` or end in a version segment, the major version is an integer of at least 1, and a fixed base version that GraphMgr does not ship makes the type unresolved.
- 2027-01-02 (GitHub issue #51, narrow review of PR #52): Related Artifacts: REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0, DEC 5402a723-e5b3-470e-898a-cd19d35ca777 and DEC ad34e8d1-ba76-4176-affc-31f843d94961, which the statement and the Notes cite. The statement is unchanged.
