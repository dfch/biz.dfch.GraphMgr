---
classification: null
created: '2026-12-22T18:48:29.120+01:00'
id: 63283550-ca5c-4953-b894-fe91811f9a60
status: draft
type: vcr
updated: '2027-01-02T09:40:58.019+01:00'
version: 1.1.0
---

# Verification of Classes from JSON Schema

## Verifies

REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema

This record defines how it is verified that, at start, GraphMgr generates an in-memory class for each type defined by a JSON Schema, derived from the declared base version and with init accessors only, and validates the entities of that type against that schema; that invalid envelope namespaces and major versions stop the start; and that a fixed base version that GraphMgr does not ship makes the type unresolved.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A class is generated at start for every JSON Schema type

After start, the core library holds one runtime class for each JSON Schema type, with one property per schema property and a C# type that matches the schema type (string, integer, number, boolean, array, object).

#### Test Steps

1. Define three JSON Schema types that together use every scalar schema type, an array and a nested object.
2. Start GraphMgr and wait for ready.
3. Through the core library's diagnostic interface, read the runtime class of each type.
4. Assert that each class exists and that its properties and property types match the schema.

### AC-002 (Test): Entities of a JSON Schema type are validated against that schema

An entity that violates its schema is rejected on write and is reported as an invalid line on load; a valid entity is accepted.

#### Test Steps

1. Create a valid entity of each type; assert that it is accepted.
2. Create an entity that violates one constraint of its schema (type, `required`, `enum`, `minimum`, `pattern`); assert that each is rejected and that no shard file changed.
3. Write such an entity as a shard line outside the API; after detection, assert that it is reported as an invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4).

### AC-003 (Test): Schema constructs without a C# mapping are kept as raw JSON

A type-specific attribute governed by `oneOf` or `patternProperties` is kept as raw JSON in the generated class, validated against the schema, and written back unchanged.

#### Test Steps

1. Define a JSON Schema type with one `oneOf` property and one `patternProperties` object.
2. Write a shard line with valid values for both outside the API and let GraphMgr load it.
3. Update only the entity's name through the core library.
4. Assert that the two attributes in the rewritten line equal the original JSON values.

### AC-004 (Inspection): Classes are generated with Reflection.Emit, without a compiler

Source inspection confirms that the classes are generated with Reflection.Emit and that no compiler (for example Roslyn) is invoked at runtime.

### AC-005 (Analysis): Memory per entity of the generated classes is compared with the spike objects

The memory per entity of the generated classes is measured at implementation start (M2 `rss` / entities, as in `spike/perf` at tag `spike-perf-results`) on the reference data sets s1m and s12m (synthetic, `spike/perf`) and compared with the 340 to 470 bytes per entity of the perf spike objects (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 7.4). A value above 470 bytes per entity is reported to the owner with its effect on the T2 limit (16 GiB at s12m, `spike/perf/README.md` section 14).

### AC-006 (Test): The generated class derives from the declared base and is init-only

The class generated for a JSON type derives from the base version its envelope declares, fixed or latest, and every property has an init accessor (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, DEC ad34e8d1-ba76-4176-affc-31f843d94961).

#### Test Steps

1. Define a JSON node type F with the fixed base version 1 and a JSON node type L with the latest base version; start GraphMgr.
2. Assert that the class of F derives from `Biz.Dfch.GraphMgr.Model.V1.Node`, that the class of L derives from the latest version of the built-in `Node` that GraphMgr ships, and that no public property of either class has a setter that is not init-only.

### AC-007 (Test): Invalid envelope namespaces and major versions stop the start

IF an envelope declares a namespace that starts with `Biz.Dfch.GraphMgr` or ends in a version segment, or a major version that is not an integer of at least 1, THEN GraphMgr does not reach ready, exits with a non-zero code and an error that names the type, and changes no data file.

#### Test Steps

1. For each of the envelopes below, add the JSON type alone, record the bytes of the data directory and start GraphMgr: namespace `Biz.Dfch.GraphMgr.Custom`; namespace `Biz.Dfch.GraphMgrX`; namespace `Company.Product.Types.V1`; major version `0`; major version `1.5`.
2. Assert for each that GraphMgr exits with a non-zero code before ready, that the error names the type, and that the data directory is byte-identical to step 1.

### AC-008 (Test): A fixed base version that GraphMgr does not ship makes the type unresolved

IF a JSON type declares a fixed base version that GraphMgr does not ship, THEN GraphMgr reaches ready, does not load the type, and loads its entities as entities whose type does not resolve.

#### Test Steps

1. Define a JSON node type B with a fixed base version that GraphMgr does not ship (for example 99), and put a line of type B into a node shard outside the API; start GraphMgr.
2. Assert that GraphMgr reaches ready, that type B is reported as not loaded, and that the entity of the line is loaded as an entity whose type does not resolve (marked `missingType`, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

## More Information

Deciding DEC: DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (JSON Schema to class with Reflection.Emit, not C# to JSON Schema). Validation with JsonSchema.Net: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 and DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b. When the validation runs (before or after ready) is verified with REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c. Related REQs: REQ 7875b04d-3141-4c52-a613-78c4dcf952ed, REQ 2026f706-e8cd-42c7-be67-db7746c16374, REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:40:48.826+01:00 - AC-008 criterion (GitHub issue #51)

AC-008 gets its criterion paragraph, as the other criteria have (narrow review of PR #52).

### 2027-01-02 08:53:55.687+01:00 - Envelope rules (GitHub issue #51)

Updated for the changed statement of REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b (second review of PR #52): new AC-006 (base version, init accessors only), AC-007 (invalid envelope namespaces and major versions stop the start) and AC-008 (a fixed base version that GraphMgr does not ship makes the type unresolved).

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
