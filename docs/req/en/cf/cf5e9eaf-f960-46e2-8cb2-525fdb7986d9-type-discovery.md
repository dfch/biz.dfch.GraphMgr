---
classification: null
created: '2026-12-21T15:50:44.507+01:00'
id: cf5e9eaf-f960-46e2-8cb2-525fdb7986d9
status: draft
type: req
updated: '2026-12-21T15:50:44.507+01:00'
version: 1.0.0
---

# Type Discovery

GraphMgr shall provide a JSON Schema for every type to API clients; for C# types that schema shall be derived at runtime and never stored.

## Description

Clients get one description of every type, whatever its definition (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). For a JSON type (REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b) it is the stored schema of the type; for a C# type (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff) GraphMgr derives it from the class at runtime, so it cannot drift from the class. The REST API and the MCP server expose it through the core library (REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393).

## Characteristics

1. Functional Suitability
2. Compatibility

## Level

SRS

## Priority

20

## Tags

- type-system
- api

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393: REST and MCP as Thin Wrappers

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: with C# types, the JSON Schema of a type is no longer always a stored file; clients need it for every type. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
