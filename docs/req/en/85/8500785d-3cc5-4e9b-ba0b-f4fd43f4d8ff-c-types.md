---
classification: null
created: '2026-12-21T15:49:48.001+01:00'
id: 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff
status: draft
type: req
updated: '2027-01-02T08:53:41.584+01:00'
version: 1.1.0
---

# C# Types

GraphMgr shall load type definitions written as C# classes from assemblies in a configured directory at start and shall run their behaviour (computed attributes, validation rules and hooks) in the write path; a hook shall affect only the entity being written, by returning a changed copy of it, shall not write other entities, and may reject the write; IF the copy that a hook returns changes `id`, `type`, `created`, `src` or `dst`, THEN GraphMgr shall reject the write; IF a full type name is defined both as a JSON Schema and as a C# class, an entity type is generic, a C# entity type has a public property whose setter is not init-only, or the namespace of a C# entity type starts with `Biz.Dfch.GraphMgr`, THEN GraphMgr shall refuse to start; IF an assembly references a type or member outside the configured allow-list, THEN GraphMgr shall refuse to load it.

## Description

A type is defined either by a JSON Schema or by a C# class, never both (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). C# types are for types that need behaviour. The behaviour runs inside the single write path of the core library (REQ 1676df3d-7581-406f-8367-df24cb780bb6) and under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), so a slow hook delays all writes. The limits on hooks keep every write to one entity and one shard. A C# edge type declares its allowed endpoint node types with attributes (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816). Adding or changing a C# type needs a new assembly in the configured directory and a restart; type extension without code deployment (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed) is the JSON path. Loading assemblies at start rules out Native AOT (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). C# type code runs inside GraphMgr with its full rights, and .NET has no in-process sandbox (RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7). Therefore GraphMgr checks, at load time and with `System.Reflection.Metadata`, the types and members that each assembly references against a configured allow-list. Not allowed, at least: file and network access (`System.IO.*`, `System.Net.*`), process start (`System.Diagnostics.Process`), reflection and code generation (`System.Reflection.*`, `System.Reflection.Emit`; `Type.GetType` by name would bypass the list), native code (P/Invoke, `DllImport`) and `unsafe` code. Allowed: primitive types, `System.Collections.*`, `System.Text.*`, `System.Linq` and the GraphMgr type API, which is the assembly `Biz.Dfch.GraphMgr.Model` with the built-in types `Node` and `Edge` that every custom type derives from (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030). That assembly depends only on the .NET base class library and on no other GraphMgr assembly; the architecture rule `ModelMustNotDependOnOtherGraphMgrAssemblies` in `tests/Biz.Dfch.GraphMgr.Architecture.Tests` enforces this (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030). The allow-list is defence in depth, not a security boundary; out-of-process execution of type code was considered and rejected (inter-process communication in the write path, T3, complexity).

## Characteristics

1. Functional Suitability
2. Maintainability

## Level

SRS

## Priority

20

## Tags

- type-system
- extensibility
- csharp

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: types that need behaviour are defined as C# classes; either JSON Schema or C# class per type, never both. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, RSK walkthrough, Task 135.130): statement extended: IF an assembly references a type or member outside the configured allow-list, THEN GraphMgr shall refuse to load it; the allow-list content is in the description. Reason: C# type code runs with the full rights of GraphMgr and .NET has no in-process sandbox (RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7); the load-time check is defence in depth, not a security boundary; out-of-process execution was rejected. Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (`## Updates` of 2026-12-22).
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.140), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030: Description: the GraphMgr type API of the allow-list is named: the assembly `Biz.Dfch.GraphMgr.Model`. The statement is unchanged.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 150.110), final review finding B1: Description: the assembly `Biz.Dfch.GraphMgr.Model` depends only on the .NET base class library, enforced by the architecture rule `ModelMustNotDependOnOtherGraphMgrAssemblies` (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030).
- 2027-01-01, owner decisions after the review of PR #52 (GitHub issue #51): statement changed: a hook returns a changed copy of the entity being written, because entities are immutable (copy-on-write, DEC ad34e8d1-ba76-4176-affc-31f843d94961); the duplicate check compares full type names, and a generic entity type, open or closed, stops start-up (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).
- 2027-01-02, owner decisions (GitHub issue #51, second review of PR #52): statement changed: a C# entity type with a public property whose setter is not init-only stops start-up (immutable entities are enforced, DEC ad34e8d1-ba76-4176-affc-31f843d94961); a hook whose copy changes `id`, `type`, `created`, `src` or `dst` makes the write fail; the namespace rule of DEC 5402a723-e5b3-470e-898a-cd19d35ca777 (not `Biz.Dfch.GraphMgr`) is stated for C# types.
