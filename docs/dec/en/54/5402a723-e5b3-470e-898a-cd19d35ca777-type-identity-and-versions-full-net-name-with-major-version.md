---
classification: null
created: '2026-12-31T23:30:06.246+01:00'
id: 5402a723-e5b3-470e-898a-cd19d35ca777
status: accepted
type: dec
updated: '2027-01-02T08:55:30.967+01:00'
version: 1.1.0
---

# Type Identity and Versions: Full .NET Name with Major-Version Namespaces

## Context and Problem Statement

Every node and every edge carries a `type` (REQ 2026f706-e8cd-42c7-be67-db7746c16374), and a type is defined by a JSON Schema or by a C# class (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). How a type is named, how a type definition evolves without breaking stored entities, where the version of a type is kept, and what happens to an entity whose type no longer resolves must be decided. The questions were elicited in QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 (7.0010 type identity, 7.0020 type evolution, 7.0030 `schema_version`, 7.0040 missing types, 7.0060 the version of a JSON type, 7.0070 dropping old versions) and QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (7.0030, built-in types), and answered by the owner between 2026-12-29 and 2026-12-31.

This DEC supersedes DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105, which decided the same questions in part; its later owner decisions were recorded only in its `## Updates` section, so its decision text no longer stated the decision in force. This DEC states the whole decision in its own text.

## Decision Drivers

- Stored entities must stay valid when a type definition changes: a changed type is like a changed SQL schema, existing data stays (QA 6395a109 7.0020, owner rationale).
- One identity per type across both definition mechanisms, so that the duplicate-name check of DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d works.
- The type of an entity is immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374); a type change is a delete and a create.
- GraphMgr migrates no stored lines (owner answer to QA 6395a109 7.0020) and runs no git commands (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f); a migration would rewrite shards the user must commit.
- The version notation must not force an exception from the .NET naming rules: CA1707 forbids underscores in identifiers, also in namespaces.
- The built-in types live in the assembly `Biz.Dfch.GraphMgr.Model`, and every custom type derives from `Node` or `Edge` (QA 0f5ed941 7.0030).

## Considered Options

Type identity (QA 6395a109 7.0010): (1) an explicit stable name per definition, (2) the fully qualified .NET name, (3) a hybrid of simple names and full names. Type evolution (QA 6395a109 7.0020): (4) only compatible changes, a breaking change needs a new type, (5) a breaking change with a migration of the stored lines, (6) old versions kept, with the version in a versioned namespace. Version of a JSON type (QA 6395a109 7.0060): (7) fields in the envelope, (8) a path convention. Notation of the version segment: (9) `V<major>_<minor>_<patch>`, for example `V1_0_0`, (10) the major version only, `V<major>`, for example `V1`.

## Decision Outcome

The owner decided options 2, 6, 7 and 10.

- Type string: the `type` of an entity is the full .NET name of its type, also for the built-in types and for types without a version: `Biz.Dfch.GraphMgr.Model.V1.Node`, `Biz.Dfch.GraphMgr.Model.V1.Edge`, `Company.Product.Types.V1.MyNode`, `Company.Product.Types.MyNode` (QA 6395a109 7.0010; QA 0f5ed941 7.0030). GraphMgr uses the whole type string as the identity of the type.
- No generic entity types: an entity type must not be generic, neither open nor closed, because the full .NET name of a closed generic type contains the assembly names and versions of its type arguments; its base classes may be generic, for example `class Machine : MachineBase<int>` with the type string `Company.Product.Types.V1.Machine`. A generic entity type is an error that stops start-up (owner decision of 2027-01-01).
- Namespaces of user types: a user type, JSON or C#, lives in its user's own namespace, which must not start with `Biz.Dfch.GraphMgr` (a plain prefix, so `Biz.Dfch.GraphMgrX` is excluded too); a user type whose namespace does is an error that stops start-up, like a type name defined twice (QA 6395a109 7.0010, 7.0060; owner decision of 2026-12-31).
- Renames: renaming or moving a type changes its full name, so it is a new type; the stored entities keep the old type string (QA 6395a109 7.0010).
- Versions: a type should use a versioned namespace; it is not mandatory. The version segment is `V` followed by the major version, an integer of at least 1 written without leading zeros (`V1`, `V2`, `V10`; so the segment matches `^V[1-9]\d*$`), and it is part of the type string. There is no minor or patch part. A type without a versioned namespace is accepted; it is harder to maintain, which is the concern of the user who defined it (QA 6395a109 7.0020; owner decisions of 2026-12-31 and 2027-01-01).
- Position of the version segment: the version segment is the last segment of the namespace. For a nested type, it is still the last segment of the namespace, but not the last part before the type's own name: the containing types follow it, joined with `+` as in the full .NET name, for example `Company.Product.Types.V1.Outer+Inner` for the class `Inner` nested in `Outer`. In a type string, the namespace is the part before the last `.` that precedes the first `+`, or, without a `+`, the part before the last `.`; the type is versioned if the last segment of that namespace is a version segment (owner decisions of 2026-12-31 and 2027-01-01).
- Breaking change: following semantic versioning, as long as a changed type reads and writes correctly, it keeps the same major version; otherwise the change is breaking and the type gets the next major version, which may stay loaded next to the old one (QA 6395a109 7.0020; owner decision of 2026-12-31).
- Built-in types: the built-in types are versioned too. `Node`, `Edge`, their base class `Entity` and the interfaces `IEntity`, `INode`, `IEdge` and `IUndirectedEdge` live in the namespace `Biz.Dfch.GraphMgr.Model.V1` of the assembly `Biz.Dfch.GraphMgr.Model`; the helpers that are not entity types (`Categories`, `EntityValues`) stay in `Biz.Dfch.GraphMgr.Model` (owner decisions of 2026-12-31). All versions of the built-in types (`V1`, later `V2`, ...) are in one assembly, `Biz.Dfch.GraphMgr.Model`, separate from the core library, so that C# types can reference them (owner decision of 2027-01-01).
- Base version of a custom type (owner decision of 2027-01-01): a C# type always derives from a fixed version of a built-in type, for example `Biz.Dfch.GraphMgr.Model.V1.Node`, because it is compiled against it. A JSON type chooses its base in its definition: either a fixed version (`V1`, `V2`, ...) or the latest version, that is, the newest major version of the built-in types that GraphMgr ships. The name and the form of this setting are decided at implementation. The base version is not part of the type string of the custom type.
- No separate version attribute: there is no `schema_version`; the version lives only in the type string (QA 6395a109 7.0030).
- JSON types: the envelope of a JSON type declares a required namespace and, optionally, its major version, an integer of at least 1; GraphMgr assembles the type string from namespace, version segment `V<major>` and type name (`Company.Product.Types.V1.MyNode`). Without a version the type string has no version segment (`Company.Product.Types.MyNode`). The declared namespace must not itself end in a version segment, so that the version is declared in one place only; a namespace that does is an error that stops start-up. The names of the envelope fields are decided at implementation (QA 6395a109 7.0060; owner decision of 2027-01-01).
- Dropping an old version: GraphMgr sets no rule; the type's author decides by the usual lifecycle and roadmap planning. Entities of a dropped version are entities whose type does not resolve (QA 6395a109 7.0070; owner decision of 2026-12-31).
- A type that does not resolve (QA 6395a109 7.0040; owner decisions of 2026-12-31 and 2027-01-01):
  - GraphMgr still reads the entity. The entity keeps its stored `type` string, is marked with the derived state `missingType` (DEC ad34e8d1-ba76-4176-affc-31f843d94961), and is represented by the latest version of the built-in `Node` or `Edge` of its kind (a line in `nodes/` is a node, a line in `edges/` an edge), with the core attributes; its type-specific attributes are not shown. If the built-in type cannot read the line, the line is invalid and REQ d20e1a61-7dad-4978-812b-53f35287acf4 applies.
  - GraphMgr can neither change nor delete the entity, neither directly nor through a cascade delete. This applies to the entity, not to its shard: the other entities of the shard stay writable, and the line of the entity is written back unchanged.
  - Deleting a node that has an edge whose type does not resolve is rejected as a whole, as for a read-only shard (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).
  - An edge whose type does not resolve is treated as directed and is followed in traversals like any other edge. It can still be dangling (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6); where a dangling edge could otherwise be deleted, "cannot be deleted" takes precedence.
  - An edge can be created to or from a node whose type does not resolve, because creating an edge does not change its endpoint nodes, if the endpoint constraints of the new edge's type can be decided from the stored type string of the node; otherwise the write is rejected (fail closed; see QA 6395a109 7.0050, open).
  - The way out is to fix the type set (provide the type again) or the data set (edit or remove the lines).

### Consequences

- This DEC refines DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: the duplicate-name check compares full .NET names, and the envelope of a JSON type carries the namespace and the major version in addition to `allowedSrcTypes` and `allowedDstTypes`. The allowed endpoint types of an edge type (REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816) and the names compared by the duplicate check are full type strings.
- Two major versions of a type are two types for GraphMgr. An entity keeps the version it was created with, because its type is immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374); moving an entity to a new major version is a delete and a create. Nothing is migrated.
- A compatible change of a type is made in place, in the same major version; the minor and patch level of a type are not recorded in the type string. The author of the type applies the breaking-change rule; GraphMgr does not compare versions of a type, and a stored line that no longer validates is handled like any other invalid line (REQ d20e1a61-7dad-4978-812b-53f35287acf4).
- The built-in types follow the same rules: a breaking change of them ships as `Biz.Dfch.GraphMgr.Model.V2`; C# types and JSON types with a fixed base keep deriving from the `V1` types, and lines of `V1` types keep their type strings. A JSON type whose base is the latest version derives from `V2` once GraphMgr ships it; if its stored lines no longer read correctly on the new base, they become invalid lines as soon as GraphMgr is upgraded, and their shards are read-only until the type set or the data set is fixed (REQ d20e1a61-7dad-4978-812b-53f35287acf4). The author changed nothing, and the type string of the JSON type cannot get a new major version after the fact; an author who wants to exclude this chooses a fixed base. A JSON type whose fixed base is a version that GraphMgr no longer ships cannot be loaded, so its entities are entities whose type does not resolve.
- The underscore-free notation needs no exception from the .NET naming rules, neither in GraphMgr nor in the projects of type authors.
- The type string is part of every stored line, so a long namespace costs bytes in every line.

### Confirmation

Owner acceptance of this DEC. At implementation: tests that the type string of C# and JSON types is the full .NET name, including `+` for nested types; that the built-in types are `Biz.Dfch.GraphMgr.Model.V1.Node` and `Biz.Dfch.GraphMgr.Model.V1.Edge`; that a JSON type's string is assembled from its envelope with the segment `V<major>`; that the version is read from the last segment of the namespace, also for nested types; that a generic entity type, a user type whose namespace starts with `Biz.Dfch.GraphMgr`, a JSON envelope namespace that ends in a version segment, and the same full name defined as JSON and as C# each stop start-up; and that an entity whose type does not resolve keeps its type string, is marked `missingType`, cannot be changed or deleted, blocks a cascade delete, and can still be the endpoint of a new edge when the endpoint constraints can be decided.

## Roles and Responsibilities

### Accountable

The project owner, who answered QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0010 to 7.0040, 7.0060 and 7.0070 between 2026-12-29 and 2026-12-31, and decided the review findings of PR #52 on 2027-01-01.

### Responsible

- The GraphMgr development team (type loading, the type registry).

### Consulted

- Two independent reviews of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (2026-12-30, 2026-12-31).
- Two independent reviews of PR #52 (2027-01-01, 2027-01-02).

### Informed

- Authors of custom types.
- All future maintainers of the GraphMgr specification documents.

## Tags

- type-system
- versioning
- identity

## Source

DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 with its `## Updates` entries of 2026-12-31; QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 (7.0010 to 7.0040, 7.0060, 7.0070) and QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 ("Decisions in force", type line); GitHub issues #29 and #51.

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery
- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0: Entities Whose Type Does Not Resolve

### Decisions

- DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105: Type Identity and Versions: Full .NET Name with Versioned Namespaces

  Superseded by this DEC as of 2026-12-31.

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

  Refined by this DEC: type names are full .NET names, and the envelope of a JSON type carries its namespace and major version.

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Other Artifacts

- QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: GraphMgr Type Definition and Evolution — Elicitation Q&A (2026-12-27/28)
- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)

## Pros and Cons

### Option 1: an explicit stable name per definition

Pros: the identity does not change when a class or a file is renamed or moved. Cons: a second name next to the class name; both definition mechanisms need a field or an attribute for it.

### Option 2: the fully qualified .NET name (chosen)

Pros: no second name; the same rule for C# and JSON types; namespaces separate the types of different users. Cons: renaming or moving a type makes it a new type; long names in every line.

### Option 3: a hybrid of simple names and full names

Pros: short names for display. Cons: two identities that must be kept in step.

### Option 4: only compatible changes

Pros: one version of a type at any time. Cons: a breaking change needs a new type name; no way to evolve a type step by step.

### Option 5: breaking changes with a migration

Pros: the stored lines always match the newest version. Cons: GraphMgr would rewrite shards, which conflicts with DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f; a failed migration leaves mixed data.

### Option 6: old versions kept, version in the namespace (chosen)

Pros: nothing migrates; every entity validates against the version it was created with; the version is visible in the type string. Cons: versions accumulate; moving an entity to a new version is a delete and a create.

### Option 7: namespace and version as fields in the envelope (chosen)

Pros: the smallest change to the envelope left open by DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d; the file location does not matter. Cons: the envelope must be read to know the type string.

### Option 8: a path convention for the version of a JSON type

Pros: the version is visible in the file system. Cons: moving a file changes the type; a second source of truth next to the envelope.

### Option 9: `V<major>_<minor>_<patch>`

Pros: the full semantic version is visible in the type string. Cons: the underscores violate CA1707, so GraphMgr and every project with types must suppress the rule; every minor or patch change creates a new type, whose entities can only be reached by a delete and a create.

### Option 10: `V<major>` (chosen)

Pros: the usual .NET convention (for example `Google.Cloud.Vision.V1`); no exception from the naming rules; as in semantic versioning, only a breaking change creates a new type identity. Cons: compatible changes are made in place, so the type's author must apply the breaking-change rule; the minor and patch level are not recorded in the type string.

## More Information

The details and the history of each point are in the questions of QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 named above and in the `## Updates` section of DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105; text there marked "[Replaced ...]" or "replaced" is history. Open in QA 6395a109: how edge endpoint constraints are expressed (7.0050).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 08:53:19.672+01:00 - Owner decisions after the second review of PR #52 (GitHub issue #51)

Owner decisions of 2027-01-02, worked into the text above: the consequence of the latest base version is stated as it is (after an upgrade, lines that the new base cannot read become invalid lines and their shards read-only); one term, "the latest version of the built-in `Node` or `Edge`", replaces "the current built-in"; the rules for entities whose type does not resolve are stated in the new REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0; the second review is listed under Consulted.

### 2027-01-01 09:14:39.875+01:00 - Owner decision: base version of custom types (GitHub issue #51)

Owner decision of 2027-01-01, worked into Decision Outcome and Consequences above: a C# type always derives from a fixed version of a built-in type, because it is compiled against it; a JSON type chooses in its definition between a fixed version and the latest version of the built-in types; all versions of the built-in types are in one assembly, `Biz.Dfch.GraphMgr.Model`, separate from the core library.

### 2027-01-01 08:53:36.436+01:00 - Owner decisions after the review of PR #52 (GitHub issue #51)

Owner decisions of 2027-01-01 on the findings of an independent review, worked into the text above: no generic entity types, open or closed; the version segment is `V` plus a major version of at least 1 without leading zeros (`^V[1-9]\d*$`, was `^V\d+$`); how the namespace and the version segment are found in a type string; a JSON envelope namespace must not end in a version segment, and the envelope's major version is an integer of at least 1; the breaking-change rule in the owner's own words, without the gloss "every line that was valid before stays valid and keeps its meaning", and the next major version "may stay loaded" next to the old one; for a type that does not resolve: the entity keeps its type string and is marked `missingType`, cannot be deleted through a cascade either, such an edge is followed in traversals, "cannot be deleted" takes precedence over the deletion of dangling edges, and a new edge to or from such a node is rejected when its endpoint constraints cannot be decided from the stored type string. The decision driver on the naming rules is reworded; the related requirements are completed. The decision of this DEC is otherwise unchanged.

### 2026-12-31 23:30:11.092+01:00 - Accepted

Accepted on the owner's instruction of 2026-12-31 (GitHub issue #51) to create this DEC and supersede DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105; status draft -> proposed -> accepted.

### 2026-12-31 23:29:19.377+01:00 - Created

Created to supersede DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 on the owner's request of 2026-12-31 (GitHub issue #51): its owner decisions of 2026-12-31 (major-only version segment, its position, breaking changes, versioned built-in types, types that do not resolve, dropping old versions) were recorded only in its `## Updates` section, and the decision text no longer stated the decision in force. This DEC states the whole decision; no decision is new.
