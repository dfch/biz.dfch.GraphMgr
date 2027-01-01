---
classification: null
created: '2026-12-22T18:47:37.626+01:00'
id: ff131e0d-d6de-4e8b-92a4-9e8a11a30279
status: draft
type: vcr
updated: '2027-01-01T09:00:12.751+01:00'
version: 1.1.0
---

# Verification of Typed Entity

## Verifies

REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

This record defines how the common core of nodes and edges is verified: every entity carries the core attributes id (lowercase canonical UUID), type, name, description, category, status, labels, created and updated, plus type-specific attributes validated against its type definition; id, type and created are immutable; created and updated are set by GraphMgr, which ignores caller-supplied values for them; all other attributes are updatable in place. Category, status and labels are verified in VCR 7cc7e93d-d59e-4454-ad80-bf3b656acbda, the ETag and writes that change no value in VCR d88bf73d-6208-4462-aeb6-344738bda0fd.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A created node and a created edge carry all core attributes

Each entity created through the core library has id, type, name, description, category, status, labels, created and updated; a description that is not given is `""`; the id is a lowercase canonical UUID; there is no `schema_version`, no `createdBy` and no `updatedBy`.

#### Test Steps

1. Create a node with a name and no description, and a node and an edge with a name and a description.
2. Read each entity and its shard line.
3. Assert that each holds id, type, name, created and updated, that the description is `""` where none was given and the given text otherwise, that no entity and no line holds `schema_version`, `createdBy` or `updatedBy`, and that the id matches `^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`.
4. Attempt to create a node and an edge without a name; assert that both are rejected (name is required, owner decision K1).

### AC-002 (Test): A line whose id is not a lowercase canonical UUID is not loaded as an entity

A shard line written outside the API with an uppercase or non-canonical id (for example with braces or without hyphens) is reported as an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4).

#### Test Steps

1. Write three lines into a shard outside the API: one with an uppercase id, one with an id in braces, one with an id without hyphens.
2. After detection, assert that none of the three is in the in-memory graph and that each is reported.

### AC-003 (Test): Type-specific attributes are validated against the type definition

A create or update whose type-specific attributes violate the type definition is rejected and nothing is written; a valid one is accepted. This holds for a type defined by a JSON Schema and for a type defined by a C# class.

#### Test Steps

1. For a JSON Schema type and a C# type, create an entity with a type-specific attribute of the wrong data type and one with a missing required attribute; assert that both are rejected and that no shard file changed.
2. Create a valid entity of each type; assert that it is accepted.
3. Update a valid entity with an invalid attribute value; assert rejection and that the stored entity is unchanged.

### AC-004 (Test): id, type and created cannot be changed

An update that tries to change the id or the type is rejected, and the stored entity is unchanged. An update that sends a different created value does not change created: the value is ignored (AC-005).

#### Test Steps

1. Create a node and an edge.
2. For each, submit two updates: a new id, a new type.
3. Assert that each update is rejected and that the shard line of the entity is byte-identical to its state before the update.
4. For each, submit an update that changes only created; assert that the stored created is unchanged.

### AC-005 (Test): Caller-supplied created and updated are ignored and overwritten by GraphMgr

Whatever values a caller sends for created and updated, the write is accepted, the caller's values are ignored, and the stored values are the ones GraphMgr sets: created is the time of the create and updated is the time of the last write, both in UTC with millisecond precision. A client can therefore send back an entity it has read.

#### Test Steps

1. Create a node and an edge with a fixed test clock, sending created and updated values that differ from GraphMgr's.
2. Assert that both creates are accepted and that the stored created and updated equal the clock time; no caller value is stored.
3. Read the node, advance the clock, change its name in the read entity, and send the whole entity back as an update with its created and updated unchanged from the read; assert that the update is accepted, that created is unchanged, and that updated equals the new clock time.
4. Send an update of the edge with created and updated values that differ from the stored ones (but with the stored id and type); assert that the update is accepted, that created keeps its stored value, and that updated equals the clock time.

### AC-006 (Test): All other attributes are updated in place

name, description and type-specific attributes of a node and of an edge are updated in place: the id stays the same, and only the shard that holds the entity is rewritten.

#### Test Steps

1. Create a node and an edge; record the bytes of all shard files.
2. Update the name, the description and one type-specific attribute of each.
3. Assert that each entity keeps its id, returns the new values, and that only the shards that hold the two entities changed.

### AC-008 (Test): The type is the full .NET name of the entity's type

#### Test Steps

1. Create an entity of the built-in node type, an edge of the built-in edge type, one entity of a C# custom type in the namespace `Company.Product.Types.V1`, one of a C# custom type `Inner` nested in a class `Outer` in that namespace, and one of a JSON type whose envelope declares the namespace `Company.Product.Types` and the major version 1.
2. Assert that their types are `Biz.Dfch.GraphMgr.Model.V1.Node`, `Biz.Dfch.GraphMgr.Model.V1.Edge`, `Company.Product.Types.V1.<class name>`, `Company.Product.Types.V1.Outer+Inner` and `Company.Product.Types.V1.<type name>`, in the entities and in the lines (DEC 5402a723-e5b3-470e-898a-cd19d35ca777).
3. Add a JSON type whose envelope declares the namespace `Company.Product.Types.V1` and start GraphMgr; assert that it exits with a non-zero code before ready and that the error names the type (the envelope namespace must not end in a version segment).

### AC-009 (Test): Rules of name and description

#### Test Steps

1. Create nodes whose names contain CR, LF, U+0085, U+2028 or U+2029; assert that each write is rejected.
2. Create two nodes with the same name; assert that both are accepted.
3. Create a node whose description has several lines; assert that it is accepted unchanged.
4. Create a node with a name and with a description of 4 096 Unicode code points each (also made of emoji); assert that it is accepted; with 4 097, assert that each write is rejected.
5. Create a node whose name or description contains a lone UTF-16 surrogate; assert that the write is rejected.

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (type definition by JSON Schema or C# class); DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (typed nodes and first-class edges); DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (lowercase id prefix selects the shard). Related REQs: REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (node; VCR 1f3c66a5-8bf0-4ffd-930f-6b4a51cdbc21), REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (edge; the immutability of src and dst is verified in VCR 05aaee87-40b0-4d7e-b572-67337dbd2aaf), REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53, REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b, REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff. This record replaces the verification scope of the superseded REQ 427c23c8-e353-43f2-bb06-b361de9e1e1d and REQ aa717653-f7a0-49cb-a992-051fd93f3ac3, which had no VCR.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-01 08:59:51.906+01:00 - Type strings after the review of PR #52 (GitHub issue #51)

AC-008: the JSON type declares the namespace `Company.Product.Types` and the major version 1 (the earlier "that namespace and version" could be read as `...V1.V1...`); the built-in edge type and a nested C# type (`Outer+Inner`) are added; new step 3: an envelope namespace that ends in a version segment stops the start. AC-008 and this record cite DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105.

### 2026-12-31 21:37:07.208+01:00 - Versioned built-in types (GitHub issue #51)

AC-008: the expected type of the built-in node is now `Biz.Dfch.GraphMgr.Model.V1.Node` (was `Biz.Dfch.GraphMgr.Model.Node`), and the custom types use the namespace `Company.Product.Types.V1` (was `Company.Product.Types.V1_0_0`), after the owner decisions of 2026-12-31 recorded in DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105: the version segment is the major version only (`V<major>`), the built-in types are versioned, and the version segment is the last segment of the namespace.

### 2026-12-31 14:46:49.365+01:00 - Amended for QA 0f5ed941 (FEAT feat-48-node-edge-spec, Task 130.100)

Updated for the changed statement of REQ 2026f706-e8cd-42c7-be67-db7746c16374: `schema_version` is removed from Verifies, AC-001 and AC-005; the description is required with the default `""` (AC-001); category, status and labels are core attributes, verified in VCR 7cc7e93d-d59e-4454-ad80-bf3b656acbda. New AC-008 tests the type string (DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105), new AC-009 the rules of name and description (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080). AC-007 stays unused; it moved to VCR 975c2f85-799d-4ddd-bfec-53d2ec2d908d on 2026-12-25.

### 2026-12-25 00:24:00.000+01:00 - AC-007 moved to VCR 975c2f85 (FEAT feat-22-spec-followup, Task 161.100)

The id clause moved from REQ 2026f706-e8cd-42c7-be67-db7746c16374 into REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (Id Allocation); AC-007 moved with it to VCR 975c2f85-799d-4ddd-bfec-53d2ec2d908d and was extended there. Coverage stays full.

### 2026-12-24 23:49:30.000+01:00 - Id allocation (FEAT feat-22-spec-followup, Tasks 169.120 and 169.130)

AC-007 added for the extended statement of REQ 2026f706-e8cd-42c7-be67-db7746c16374: GraphMgr allocates ids, ignores a caller-supplied id, and chooses an id whose shard is not read-only.

### 2026-12-22 19:04:14.992+01:00 - Caller-supplied system values are ignored (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

Updated for the changed statement of REQ 2026f706-e8cd-42c7-be67-db7746c16374 (owner decision of 2026-12-22): GraphMgr ignores caller-supplied values for created, updated and schema_version and sets them itself. AC-005 now tests "ignored and overwritten" (the earlier "rejected or ignored" is removed), including the round trip of an entity that a client has read. AC-004 no longer expects the rejection of an update that sends a different created value; it checks that created stays unchanged. `## More Information` now names the new VCRs of the node and edge REQs.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 2026f706-e8cd-42c7-be67-db7746c16374 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
