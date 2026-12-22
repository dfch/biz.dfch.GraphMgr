---
classification: null
created: '2026-12-22T18:48:29.249+01:00'
id: a4752a32-c325-4e18-95df-937e8f4936f5
status: draft
type: vcr
updated: '2026-12-22T18:48:29.249+01:00'
version: 1.0.0
---

# Verification of Type Discovery

## Verifies

REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery

This record defines how type discovery is verified: GraphMgr gives API clients a JSON Schema for every type; for a JSON type it is the stored schema, and for a C# type it is derived from the class at runtime and never stored.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Every loaded type has a schema

The list of types returned to clients equals the set of loaded JSON and C# types, and a schema is returned for each.

#### Test Steps

1. Load two JSON types and two C# types (one node type and one edge type each).
2. Through the core library, list the types and request the schema of each.
3. Assert that the list contains exactly the four types and that each request returns a JSON Schema.

### AC-002 (Test): A JSON type returns its stored schema

The schema returned for a JSON type is equal, as JSON, to the stored schema of that type.

#### Test Steps

1. Request the schema of each JSON type.
2. Assert that it is equal, as parsed JSON, to the schema file of the type.

### AC-003 (Test): A C# type returns a valid schema that matches its class

The schema returned for a C# type is valid against the JSON Schema meta-schema, lists the class's properties with matching types, and accepts an entity that the write path accepts and rejects one with a wrong property type.

#### Test Steps

1. Request the schema of each C# type.
2. Validate it against the meta-schema; assert that it is valid.
3. Assert that its properties and types match the public properties of the class.
4. Validate a JSON entity accepted by the write path and one with a wrong property type against the schema; assert accept and reject.

### AC-004 (Test): The schema of a C# type is derived at runtime and never stored

No schema file for a C# type exists anywhere after start and discovery; after a changed class is loaded on restart, the returned schema follows the class.

#### Test Steps

1. Record a recursive listing of the data directory, the type directories and the working directories; start GraphMgr and request the schema of every C# type.
2. Assert that no file was created.
3. Add a property to a C# class, rebuild its assembly and restart; assert that the returned schema has the new property.

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (one description of every type; schemas of C# types derived at runtime). Related REQs: REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b, REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff, REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393 (REST and MCP expose the schemas through the core library).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
