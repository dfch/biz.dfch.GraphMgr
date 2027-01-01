---
classification: null
created: '2026-12-22T18:48:28.958+01:00'
id: b50dc3a7-1efc-4c63-982b-041e37b0edb4
status: draft
type: vcr
updated: '2027-01-01T09:00:12.282+01:00'
version: 1.1.0
---

# Verification of C# Types

## Verifies

REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types

This record defines how C# type definitions are verified: they are loaded at start from assemblies in a configured directory, their behaviour (computed attributes, validation rules, hooks) runs in the write path, a hook affects only the entity being written by returning a changed copy of it, writes no other entity and may reject the write, GraphMgr refuses to start when a full type name is defined both as a JSON Schema and as a C# class or an entity type is generic, and GraphMgr refuses to load an assembly that references a type or member outside the configured allow-list.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): C# types are loaded at start from the configured directory only

Types in an assembly in the configured directory are available after start; an assembly in another directory is not loaded; an assembly added to the configured directory while GraphMgr runs has no effect until the next start.

#### Test Steps

1. Put an assembly with node type P and edge type F into the configured directory, and an assembly with node type X into another directory; start GraphMgr.
2. Assert that P and F are listed as types and that X is not.
3. While GraphMgr runs, copy an assembly with node type Y into the configured directory; assert that Y is not listed.
4. Restart; assert that Y is listed.

### AC-002 (Test): Computed attributes and validation rules run in the write path

A computed attribute of a C# type is set on every write and stored in the shard line; a validation rule rejects an entity that breaks it and nothing is written.

#### Test Steps

1. Use a C# type with a computed attribute (for example `slug` from `name`) and a validation rule (for example `end >= start`).
2. Create an entity; assert that the shard line and the in-memory entity hold the computed value.
3. Update its name; assert that the computed value follows.
4. Create an entity with `end < start`; assert rejection and that no shard file changed.

### AC-003 (Test): A hook may return a changed copy of the entity being written or reject the write

Entities are immutable (DEC ad34e8d1-ba76-4176-affc-31f843d94961), so a hook returns a changed copy of the entity being written; that copy is stored; a hook that rejects the write makes the whole write fail with the hook's reason, and no shard file changes.

#### Test Steps

1. Use a C# type with a hook that sets an attribute to a fixed value, and a C# type with a hook that rejects entities whose name starts with `reject-`.
2. Create an entity of the first type; assert that the stored entity holds the value set by the hook.
3. Record the bytes of all shard files; create an entity of the second type named `reject-1`.
4. Assert that the write is rejected with the hook's reason and that all shard files are byte-identical to step 3.

### AC-004 (Test): A hook cannot write another entity

A hook that tries to create, update or delete another entity through the core library fails; the write of the entity being written is rejected or completes without the other change, and no other entity and no other shard changes.

#### Test Steps

1. Use a C# type whose hook tries, in turn, to create, update and delete another entity through any API reachable from the hook.
2. Record the bytes of all shard files; write an entity of that type.
3. Assert that each attempt of the hook fails, that no entity other than the one written changed, and that no shard other than the shard of that entity changed.

### AC-005 (Test): The same type name as JSON Schema and as C# class stops the start

IF a type name is defined both by a JSON Schema and by a C# class, THEN GraphMgr does not reach ready, exits with a non-zero code and an error that names the type, and changes no data file.

#### Test Steps

1. Add a JSON Schema type whose envelope gives it the same full .NET name as the C# type P (the same namespace, version and name); record the bytes of the data directory.
2. Start GraphMgr.
3. Assert that it exits with a non-zero code before ready, that the error names P and both definitions, and that the data directory is byte-identical to step 1.
4. Remove the JSON type again and add a C# node type `Company.Product.Types.V1.G<T>` (generic) to the assemblies; start GraphMgr and assert the same as in step 3 for G. Repeat with a closed generic node type registered as an entity type, for example `G<int>`. Assert that a non-generic C# node type that derives from a generic base class (`class M : MBase<int>`) is loaded, with the type string `Company.Product.Types.V1.M` (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

### AC-006 (Test): An assembly that references anything outside the allow-list is not loaded

An assembly that references `System.IO.File`, and an assembly that uses reflection, are rejected at load with an error that names the assembly and the referenced type or member; their types are not available. An assembly that uses only allowed types (primitive types, `System.Collections.*`, `System.Text.*`, `System.Linq` and the GraphMgr type API, the assembly `Biz.Dfch.GraphMgr.Model`) is loaded.

#### Test Steps

1. Put three assemblies into the configured directory: A with node type PA whose hook calls `System.IO.File.ReadAllText`; B with node type PB whose hook calls `Type.GetType` with a type name; C with node type PC whose hook uses only `System.Collections.Generic`, `System.Text.StringBuilder`, `System.Linq` and the types of `Biz.Dfch.GraphMgr.Model` (PC derives from `Node`).
2. Start GraphMgr.
3. Assert that A and B are rejected at load with an error that names the assembly and the referenced type or member (`System.IO.File`, `System.Type.GetType`), that PA and PB are not listed as types, and that PC is listed and an entity of type PC can be created.

### AC-008 (Inspection): The type API depends only on the base class library

The assembly `Biz.Dfch.GraphMgr.Model` references only assemblies of the .NET base class library, and the architecture test `ModelMustNotDependOnOtherGraphMgrAssemblies` passes in `just test-architecture`.

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON Schema or C# class per type, never both; C# types for behaviour; no Native AOT; load-time allow-list as defence in depth, `## Updates` of 2026-12-22). Related risk: RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7 (untrusted code in C# type assemblies). Related: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (hooks run under the single write lock), DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff; REQ 7875b04d-3141-4c52-a613-78c4dcf952ed, REQ 2026f706-e8cd-42c7-be67-db7746c16374, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 (endpoint attributes), REQ 1676df3d-7581-406f-8367-df24cb780bb6, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b, REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-01 08:59:51.906+01:00 - Immutable entities and generic types (GitHub issue #51)

Updated for the changed statement of REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (owner decisions of 2027-01-01): AC-003: a hook returns a changed copy of the entity being written (entities are immutable, DEC ad34e8d1-ba76-4176-affc-31f843d94961); AC-005, new step 4: a generic entity type, open or closed, stops the start, and a non-generic type with a generic base class is loaded (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

### 2026-12-31 18:27:00.733+01:00 - Type API dependencies, full names (FEAT feat-48-node-edge-spec (Task 150.110))

Final review findings B1 and B6: new AC-008 inspects that `Biz.Dfch.GraphMgr.Model` depends only on the base class library (architecture rule `ModelMustNotDependOnOtherGraphMgrAssemblies`); AC-005 compares full .NET names (DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105).

### 2026-12-31 14:50:51.764+01:00 - Type API named (FEAT feat-48-node-edge-spec, Task 130.140)

Updated for the changed description of REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030): AC-006 names the GraphMgr type API as the assembly `Biz.Dfch.GraphMgr.Model`.

### 2026-12-22 20:54:03.814+01:00 - Load-time allow-list (FEAT feat-4-spike-cmp, Task 135.130)

Updated for the extended statement of REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (owner decision of 2026-12-22): IF an assembly references a type or member outside the configured allow-list, THEN GraphMgr refuses to load it. New AC-006: an assembly that references `System.IO.File` and one that uses reflection are rejected at load; an assembly that uses only allowed types loads. Related risk: RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
