---
classification: null
created: '2026-12-21T15:47:40.620+01:00'
id: 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d
status: accepted
type: dec
updated: '2027-01-02T08:52:53.085+01:00'
version: 1.1.0
---

# Type Definitions: JSON Schema or C# Class per Type, Never Both

## Context and Problem Statement

GraphMgr stores typed nodes and edges. DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b decided that type schemas are data-driven JSON Schema files, validated generically, and rejected code-driven per-type models (then Pydantic models, a Python context). DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff chose C# / .NET 10, and DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 holds the graph as objects in memory and validates with JsonSchema.Net. In the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110) the owner asked two questions: how a type defined by a JSON Schema becomes an in-memory object, and how a type that needs behaviour (computed attributes, validation rules, hooks) is defined. This DEC records the owner's answer.

## Decision Drivers

- Type extension without code deployment (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed): adding a JSON Schema enables a type.
- Some types need behaviour that a JSON Schema cannot express: computed attributes, validation rules across attributes, hooks in the write path.
- One write path: the core library validates and writes every entity (AGENTS.md "Planned architecture"); type behaviour runs inside that path and must not bypass it.
- Typed access in .NET: the objects of the in-memory graph (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9) are classes.
- Memory per entity: the spike objects need about 340 to 470 bytes per entity in C# (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 7.4), which bounds the store size a host can hold.
- Clients need one description of every type, whatever its definition.

## Considered Options

(1) JSON to C#: every type is a JSON Schema, and GraphMgr generates a class for it at start. (2) C# to JSON: every type is a C# class, and GraphMgr derives a JSON Schema from it. (3) Both for one type: a JSON Schema and a C# class define the same type and are merged. (4) Code only: types are C# classes, there are no JSON types. (5) Either per type, never both: each type is defined either by a JSON Schema (option 1 for that type) or by a C# class (option 2 for that type); a type name that is defined both ways is an error. The pros and cons are below.

## Decision Outcome

Option 5 is chosen (owner decision of 2026-12-21): each type is defined either by a JSON Schema or by a C# class, never both.

- Type names: the name of a type is its full .NET name, including its namespace and, if the type is versioned, the major version as the last namespace segment, for example `Company.Product.Types.V1.MyNode`; the namespace of a user type must not start with `Biz.Dfch.GraphMgr` (DEC 5402a723-e5b3-470e-898a-cd19d35ca777). Every type, JSON or C#, derives from the built-in `Node` or `Edge` (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030).
- JSON types: a type file holds an envelope around the JSON Schema. The envelope declares the type's namespace, optionally its major version, and its base: a fixed version of the built-in `Node` or `Edge` or their latest version (DEC 5402a723-e5b3-470e-898a-cd19d35ca777); for an edge type it also names the allowed source and target node types (`allowedSrcTypes`, `allowedDstTypes`, as full type strings) and whether the type is undirected (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56). At start GraphMgr generates an in-memory class for each JSON type with Reflection.Emit (no compiler), derived from `Node` or `Edge`, with init accessors only, and, for an undirected edge type, implementing `IUndirectedEdge`, and validates the entities of that type against the schema with JsonSchema.Net (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). Schema constructs that have no C# mapping (for example `oneOf`, `patternProperties`) are kept as raw JSON in the generated class. The direction is JSON to class, not C# to JSON.
- C# types: classes in assemblies that GraphMgr loads at start from a configured directory. A C# type can have behaviour that runs in the write path: computed attributes, validation rules and hooks. A hook concerns only the entity being written: it returns a changed copy of it (entities are immutable, DEC ad34e8d1-ba76-4176-affc-31f843d94961) or rejects the write, and it does not write other entities; a copy that changes `id`, `type`, `created`, `src` or `dst` makes the write fail. Every public property of a C# entity type must have an init accessor instead of a setter; a type that has a setter that is not init-only stops start-up (owner decision of 2027-01-02). Which properties of a C# type are written to the line, computed ones included, is decided in DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21. The allowed source and target node types of a C# edge type are given by attributes on the class; a C# edge type is undirected when it implements `IUndirectedEdge`. The JSON Schema of a C# type is derived at runtime for clients and is never stored.
- Load-time allow-list for C# type assemblies (owner decision of 2026-12-22): C# type code runs inside GraphMgr with its full rights, and .NET has no in-process sandbox (RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7). GraphMgr therefore checks, at load time with `System.Reflection.Metadata`, the types and members that each assembly references against an allow-list; an assembly that references anything outside it is not loaded. Not allowed, at least: file and network access (`System.IO.*`, `System.Net.*`), process start (`System.Diagnostics.Process`), reflection and code generation (`System.Reflection.*`, `System.Reflection.Emit`), native code (P/Invoke, `DllImport`) and `unsafe` code; allowed: primitive types, `System.Collections.*`, `System.Text.*`, `System.Linq` and the GraphMgr type API (the assembly `Biz.Dfch.GraphMgr.Model`); optionally only signed assemblies. This is defence in depth, not a security boundary. Out-of-process execution of type code was considered and rejected (inter-process communication in the write path, T3, complexity). Applied in REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff and VCR b50dc3a7-1efc-4c63-982b-041e37b0edb4.
- One definition per type name: IF a full type name is defined both as a JSON Schema and as a C# class, THEN GraphMgr refuses to start.
- No Native AOT: Reflection.Emit and loading assemblies at start need the JIT runtime.
- Memory: the memory per entity of the generated classes is checked against the spike's 340 to 470 bytes per entity at implementation start (open).

### Consequences

- This DEC refines DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: its sub-decision "type schemas as data-driven JSON Schema files versus code-driven models per type" becomes "either, per type". Bespoke system, first-class edges and data-driven JSON types stay as decided there.
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777 refines this DEC: the duplicate check compares full .NET names, and the envelope of a JSON type carries its namespace and major version.
- Type extension without code deployment (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed) holds for JSON types. A C# type needs an assembly in the configured directory and a restart.
- Types that need behaviour are C# types; a JSON type has no behaviour beyond its schema and its envelope.
- Hooks run inside the single write path, under the single write lock of DEC ad34e8d1-ba76-4176-affc-31f843d94961, and add to the write time.
- Clients get a JSON Schema for every type (REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9): stored for JSON types, derived at runtime for C# types.
- GraphMgr is not published with Native AOT.
- Start-up adds the class generation for JSON types and the assembly loading, with the allow-list check, for C# types; neither was measured by the spike.

### Confirmation

Owner acceptance of this DEC (given on 2026-12-22, FEAT feat-4-spike-cmp). At implementation start: the memory per entity of the generated classes against the spike's 340 to 470 bytes per entity (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 7.4), and the start-up cost of the class generation.

## Roles and Responsibilities

### Accountable

The project owner, who decided this question in the REQ walkthrough of 2026-12-21.

### Responsible

- The GraphMgr development team (the implementation).

### Consulted

- The REQ walkthrough of FEAT feat-4-spike-cmp (Task 135.100).

### Informed

- All future maintainers of the GraphMgr specification documents.

## Tags

- type-system
- extensibility
- validation

## Source

Owner decision in the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110).

## Related Artifacts

### Requirements

- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

  Refined by this DEC: its sub-decision "data-driven, not code-driven" becomes "either, per type".

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces

  Refines this DEC: type names are full .NET names, and the envelope of a JSON type carries its namespace and major version.

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Risks

- RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7: Untrusted Code in C# Type Assemblies

## Pros and Cons

### Option 1: JSON to C#, every type a JSON Schema

Pros: every type is data; a new type needs no code and no restart of a build; one validation path (JsonSchema.Net). Cons: no behaviour (computed attributes, cross-attribute rules, hooks); constructs without a C# mapping stay raw JSON.

### Option 2: C# to JSON, every type a C# class

Pros: full behaviour and static typing; the schema for clients is derived. Cons: every new type needs code and an assembly; no type extension without code deployment (REQ 7875b04d-3141-4c52-a613-78c4dcf952ed).

### Option 3: both for one type, merged

Pros: a JSON type could get behaviour without being rewritten. Cons: two definitions of one type can disagree; the merge rules (which wins for an attribute, which schema is validated) add complexity and errors.

### Option 4: code only

Pros: one mechanism, full static typing. Cons: as option 2, and it removes the data-driven types that DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b chose.

### Option 5: either JSON Schema or C# class per type, never both (chosen)

Pros: data-driven types stay the default; behaviour is available where a type needs it; one definition per type, so no merge rules. Cons: two mechanisms to implement and test (class generation and assembly loading); a type that later needs behaviour moves from JSON to C#; no Native AOT; the memory per entity of generated classes is not yet known.

## More Information

### Open questions

- Memory per entity of the generated classes, against 340 to 470 bytes per entity in the spike (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 7.4).
- Start-up cost of the class generation and of loading the assemblies (not measured).
- The field names of the envelope of a JSON type (namespace, major version, base version, undirected flag; `allowedSrcTypes` and `allowedDstTypes` are named) and the names of the C# attributes: decided at implementation.
- How the allowed endpoint types of an edge type are expressed in detail (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0050).

### References

- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison (memory per entity, sections 5.5 and 7.4).
- FEAT feat-4-spike-cmp: Perf Spike: Comparison and Decisions (REQ walkthrough, Decisions Made of 2026-12-21).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:52:38.059+01:00 - Immutable custom types and hook copies (GitHub issue #51)

Owner decisions of 2027-01-02 (second review of PR #52, DEC ad34e8d1-ba76-4176-affc-31f843d94961), worked into Decision Outcome above: every public property of a C# entity type must be init-only, otherwise start-up stops; generated classes of JSON types are init-only; a hook copy that changes an immutable attribute makes the write fail.

### 2027-01-01 09:14:39.875+01:00 - Base version of JSON types (GitHub issue #51)

Owner decision of 2027-01-01 (DEC 5402a723-e5b3-470e-898a-cd19d35ca777), worked into Decision Outcome and Open questions above: the envelope of a JSON type declares its base, a fixed version of the built-in types or their latest version.

### 2027-01-01 08:06:47.189+01:00 - Text rewritten to state the decision in force (GitHub issue #51)

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Decision Outcome, Consequences, Open questions and Related Artifacts above are rewritten to include the amendments recorded in the entries below: the load-time allow-list for C# type assemblies (2026-12-22); type names as full .NET names with the major version as the last namespace segment, and the envelope with namespace and major version (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105). Also stated from decisions in force elsewhere: every type derives from `Node` or `Edge` (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 7.0030), an edge type is undirected through `IUndirectedEdge` or a flag in its envelope (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56), and which properties are written to the line is DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21. Where an entry below says that the text above is as of acceptance or unchanged, that no longer holds. Option 5 stays the decision.

### 2026-12-31 23:31:48.461+01:00 - Refined by DEC 5402a723 (supersedes DEC 3b3bb6f1)

DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105, named in the entry below, is superseded by DEC 5402a723-e5b3-470e-898a-cd19d35ca777 ("Type Identity and Versions: Full .NET Name with Major-Version Namespaces", GitHub issue #51), which refines this DEC on the same two points; the version in the envelope of a JSON type is now the major version only.

### 2026-12-31 11:04:44.547+01:00 - Refined by DEC 3b3bb6f1 (type identity and versions)

DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 ("Type Identity and Versions: Full .NET Name with Versioned Namespaces", draft as of this entry, FEAT feat-48-node-edge-spec) refines this DEC on two points, from the owner answers to QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0010 and 7.0060: a type name is the full .NET name of the type, so "one definition per type name" compares full names; and the envelope of a JSON type, left to implementation in More Information above, carries the type's namespace and version in addition to `allowedSrcTypes` and `allowedDstTypes` (the field names are still decided at implementation). The body above is as of acceptance.

### 2026-12-22 20:54:03.814+01:00 - Load-time allow-list for C# type assemblies (owner decision)

Owner decision of 2026-12-22 (FEAT feat-4-spike-cmp, RSK walkthrough, Task 135.130): C# type code runs inside GraphMgr with its full rights, and .NET has no in-process sandbox (RSK 21afb15d-ff8d-487f-b3ea-ac11977e0db7). GraphMgr loads C# type assemblies only from the configured directory and checks, at load time with `System.Reflection.Metadata`, the types and members that each assembly references against an allow-list; an assembly that references anything outside it is not loaded. Not allowed, at least: file and network access (`System.IO.*`, `System.Net.*`), process start (`System.Diagnostics.Process`), reflection and code generation (`System.Reflection.*`, `System.Reflection.Emit`), native code (P/Invoke, `DllImport`) and `unsafe` code; allowed: primitive types, `System.Collections.*`, `System.Text.*`, `System.Linq` and the GraphMgr type API; optionally only signed assemblies. This is defence in depth, not a security boundary. Out-of-process execution of type code was considered and rejected (inter-process communication in the write path, T3, complexity). Applied in REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (statement) and VCR b50dc3a7-1efc-4c63-982b-041e37b0edb4 (AC-006). The decision outcome of this DEC is unchanged.

### 2026-12-22 18:34:45.000+01:00 - Accepted

Accepted by the owner on 2026-12-22 (FEAT feat-4-spike-cmp).

### 2026-12-21 15:47:12.000+01:00 - Created

Drafted from the owner decision in the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110); refines DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b; awaiting owner acceptance.
