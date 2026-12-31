---
classification: null
created: '2026-12-31T11:04:34.290+01:00'
id: 3b3bb6f1-a637-4ab6-bc65-17518bc39105
status: accepted
type: dec
updated: '2026-12-31T18:27:20.265+01:00'
version: 1.1.0
---

# Type Identity and Versions: Full .NET Name with Versioned Namespaces

## Context and Problem Statement

Every node and every edge carries a `type` (REQ 2026f706-e8cd-42c7-be67-db7746c16374), and a type is defined by a JSON Schema or by a C# class (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d). How a type is named, how a type definition evolves without breaking stored entities, and where the version of a type is kept was not decided; DEC 39d5bf8d left the envelope of a JSON type to implementation and checked only that one type name is not defined twice. The questions were elicited in QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 (7.0010 type identity, 7.0020 type evolution, 7.0030 `schema_version`, 7.0060 the version of a JSON type) and answered on 2026-12-29 to 2026-12-31, together with QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (7.0030, built-in types). Further questions of QA 6395a109 (7.0040 missing types, 7.0050, 7.0070 to 7.0090) stay open and are tracked in GitHub issue #29.

## Decision Drivers

- Stored entities must stay valid when a type definition changes: a changed type is like a changed SQL schema, existing data stays (QA 6395a109 7.0020, owner rationale).
- One identity per type across both definition mechanisms, so that the duplicate-name check of DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d works.
- The type of an entity is immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374); a type change is a delete and a create.
- GraphMgr runs no migrations and no git commands (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f); a migration would rewrite shards the user must commit.
- The built-in types live in `Biz.Dfch.GraphMgr.Model`, and every custom type derives from `Node` or `Edge` (QA 0f5ed941 7.0030).

## Considered Options

Type identity (QA 6395a109 7.0010): (1) an explicit stable name per definition, (2) the fully qualified .NET name, (3) a hybrid of simple names and full names. Type evolution (QA 6395a109 7.0020): (4) only compatible changes, a breaking change needs a new type, (5) a breaking change with a migration of the stored lines, (6) old versions kept, with the version in a versioned namespace. Version of a JSON type (QA 6395a109 7.0060): (7) fields in the envelope, (8) a path convention.

## Decision Outcome

The owner decided options 2, 6 and 7.

- Type string: the `type` of an entity is the full .NET name of its type, also for the built-in types and for types without a version: `Biz.Dfch.GraphMgr.Model.Node`, `Biz.Dfch.GraphMgr.Model.Edge`, `Company.Product.Types.V1_0_0.MyNode` (QA 6395a109 7.0010; QA 0f5ed941 7.0030).
- Namespaces of user types: a user type lives in its user's own namespace, never in `Biz.Dfch.GraphMgr.*` (QA 6395a109 7.0010, 7.0060).
- Renames: renaming or moving a type changes its full name, so it is a new type; the stored entities keep the old type string (QA 6395a109 7.0010).
- Versions: a type should use a versioned namespace; the version is `V<major>_<minor>_<patch>` (for example `V1_0_0`) and is part of the type string. A type without a versioned namespace is accepted; it is harder to maintain, which is the concern of the user who defined it (QA 6395a109 7.0020).
- Open: whether the version segment must be the last segment of the namespace, directly before the type name.
- No separate version attribute: there is no `schema_version`; the version lives only in the type string (QA 6395a109 7.0030).
- JSON types: the envelope of a JSON type declares a required namespace and its version; GraphMgr assembles the type string from namespace, version segment and type name (`Company.Product.Types.V1_0_0.MyNode`). Without a version the type string has no version segment (`Company.Product.Types.MyNode`). The namespace must not start with `Biz.Dfch.GraphMgr`. The names of the envelope fields are decided at implementation (QA 6395a109 7.0060).

### Consequences

- This DEC refines DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: the duplicate-name check compares full .NET names, and the envelope of a JSON type carries the namespace and the version in addition to `allowedSrcTypes` and `allowedDstTypes`.
- Two versions of a type are two types for GraphMgr. An entity keeps the version it was created with, because its type is immutable (REQ 2026f706-e8cd-42c7-be67-db7746c16374); moving an entity to a new version is a delete and a create. Nothing is migrated.
- A breaking change of a type ships as a new version; the old version stays loaded as long as entities use it. When an old version can be dropped is open (QA 6395a109 7.0070).
- What happens to an entity whose type no longer resolves is open (QA 6395a109 7.0040).
- The type string is part of every stored line, so a long namespace costs bytes in every line.

### Confirmation

Owner acceptance of this DEC. At implementation: tests that the type string of C# and JSON types is the full .NET name, that a JSON type's string is assembled from its envelope, that a user type in `Biz.Dfch.GraphMgr.*` is rejected, and that the same full name defined as JSON and as C# stops start-up.

## Roles and Responsibilities

### Accountable

The project owner, who answered QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0010 to 7.0030 and 7.0060 between 2026-12-29 and 2026-12-31.

### Responsible

- The GraphMgr development team (type loading, the type registry).

### Consulted

- Two independent reviews of QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (2026-12-30, 2026-12-31).

### Informed

- Authors of custom types.
- All future maintainers of the GraphMgr specification documents.

## Tags

- type-system
- versioning
- identity

## Source

QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 (7.0010, 7.0020, 7.0030, 7.0060) and QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 ("Decisions in force", type line); FEAT feat-48-node-edge-spec, Task 110.110; GitHub issue #29.

## Related Artifacts

### Requirements

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b: Classes from JSON Schema
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9: Type Discovery
- REQ 7875b04d-3141-4c52-a613-78c4dcf952ed: Type Extension without Code Deployment

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

  Refined by this DEC: type names are full .NET names, and the envelope of a JSON type carries its namespace and version.

- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Other Artifacts

- QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: GraphMgr Type Definition and Evolution — Elicitation Q&A (2026-12-27/28)
- QA 0f5ed941-4c05-498d-9330-e72c7e2f6194: GraphMgr Node and Edge Design — Elicitation Q&A (2026-12-28)
- FEAT feat-48-node-edge-spec: Node and Edge: Align the Specification with QA 0f5ed941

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

## More Information

The details and the history of each point are in the questions of QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 named above; text there marked "[Replaced ...]" or "replaced" is history.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 18:27:00.733+01:00 - Review follow-up (FEAT feat-48-node-edge-spec (Task 150.110))

Owner decision of 2026-12-31 (final review finding B2): the namespace of every user type, JSON or C#, must not start with `Biz.Dfch.GraphMgr` (a plain prefix, so `Biz.Dfch.GraphMgrX` is excluded too); a user type whose namespace does is an error that stops start-up, like a type name defined twice. This replaces the Confirmation wording "a user type in `Biz.Dfch.GraphMgr.*` is rejected" above, which named neither the C# case nor the reaction.

Clarifications from the final review, no new decision:

- Open, as in QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: when an old version of a type may be dropped (7.0070); the sentence "the old version stays loaded as long as entities use it" in Consequences above is not a retention rule. Also open: which changes of a type count as breaking (7.0020).
- Decision Drivers above cite DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f for "runs no migrations and no git commands"; that DEC covers only that GraphMgr runs no git commands. That nothing is migrated is the owner answer to QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0020.
- Because the type string is the full .NET name, the allowed endpoint types of an edge type (`allowedSrcTypes`, `allowedDstTypes`, REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816) and the type names compared by the duplicate check are full type strings.

### 2026-12-31 11:37:01.285+01:00 - Accepted

Accepted by the owner on 2026-12-31 (FEAT feat-48-node-edge-spec, Task 110.130); status draft -> proposed -> accepted.

### 2026-12-31 11:04:34.290+01:00 - Created

Drafted from QA 6395a109 (7.0010 to 7.0030, 7.0060) and QA 0f5ed941 "Decisions in force (as of 2026-12-31)" (FEAT feat-48-node-edge-spec, Task 110.110); refines DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d; awaiting owner acceptance.
