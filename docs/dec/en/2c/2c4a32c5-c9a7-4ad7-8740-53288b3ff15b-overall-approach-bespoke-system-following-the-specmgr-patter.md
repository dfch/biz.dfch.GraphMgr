---
classification: null
created: '2026-10-13T03:52:04.972+02:00'
id: 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b
status: accepted
type: dec
updated: '2027-01-01T08:07:33.402+01:00'
version: 1.1.0
---

# Overall Approach: Bespoke System Following the specmgr Pattern

## Context and Problem Statement

biz.dfch.GraphMgr must manage a generic, typed node/edge network: nodes and edges carry a fixed set of core attributes (REQ 2026f706-e8cd-42c7-be67-db7746c16374: `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `created`, `updated`, plus `files` for nodes and `src`, `dst` for edges) plus type-specific attributes, and edges are typed, UML-connector-like entities with their own attributes, directed from `src` to `dst` unless their type is undirected (REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56). The whole structure must be controlled through an ABI, a REST API, and an MCP server, and every change must be committable to git for precise, reviewable history (see PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control). A research pass found no mainstream library that packages exactly this combination; the closest prior art (PKM tools, Structurizr DSL, TerminusDB/Dolt, DOT/GraphML/GEXF, RDF/Turtle + SPARQL, networkx/Kùzu as a derived index) each misses at least one constraint.

## Decision Drivers

- Git-native text storage: every node and edge is one line in sharded plain-text files, diffable and reviewable with standard git tooling (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
- Generic, extensible model: not tied to one domain; new types must be addable without deploying new code.
- First-class typed edges: edges need their own id, type, direction, and type-specific attributes, and the API must enforce referential integrity at edge write time.
- Governed access: all writes go through one controlled path (ABI/REST/MCP) with locking and validation; direct manual editing must still be tolerated.
- Proven pattern: the specmgr system demonstrates core attributes per entity, per-type validation, and thin transport layers in one fixed domain.

## Considered Options

Three paths were weighed: (1) build a bespoke system following the specmgr pattern, generalized to a generic typed graph with dedicated edge entities; (2) adopt a standards-based graph (RDF/Turtle + SPARQL, e.g. rdflib or Oxigraph); (3) adopt Structurizr DSL if the domain were purely software architecture. Within the chosen path, two sub-decisions were made: edges as first-class stored entities versus inline reference tags inside node records, and type definitions as data-driven JSON Schema files versus code-driven models per type.

## Decision Outcome

Option 1 is chosen: a bespoke system following the generalized specmgr pattern. Edges are first-class, separately stored entities (not inline tags), which lets the API reject an edge whose src or dst does not resolve to an existing node at write time. A type is defined either way, per type, and never both ways (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d): as a data-driven JSON Schema file under `schemas/node/` or `schemas/edge/`, validated generically with JsonSchema.Net (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff, DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), so that adding such a type means adding a schema file, not shipping code; or, for a type that needs behaviour, as a C# class.

### Consequences

- Maximum control over storage, validation, and concurrency, at the cost of building and maintaining the system itself.
- Hard referential integrity at edge write time, a deliberate departure from specmgr's soft, inline-tag integrity.
- Extensibility without code deployment for JSON types; C# types add static type checking and behaviour, at the cost of deploying code (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d).
- The remaining engineering concerns (storage layout, change detection, query index, concurrency, type identity) are recorded in the sibling decisions (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, DEC ad34e8d1-ba76-4176-affc-31f843d94961, DEC 5402a723-e5b3-470e-898a-cd19d35ca777).

### Confirmation

The user confirmed the bespoke path, the dedicated edge entities, and the data-driven JSON Schema files during the 2026-10-10/11 design discussion (first-conversation.md sections 1, 2, and 3); the owner refined the type definitions to "JSON Schema or C# class per type" on 2026-12-21 (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d).

## Roles and Responsibilities

### Accountable

The project owner (user of the 2026-10-10/11 design discussion).

### Responsible

- The GraphMgr development team (to be assigned at implementation start).

### Consulted

- The 2026-10-10/11 design discussion, including the assistant's prior-art research findings.

### Informed

- All future maintainers of the GraphMgr specification documents.

## Tags

- architecture
- approach
- extensibility

## Source

Session ses_ed8c0da78ffeLB78W5hsXJNOor, recorded in first-conversation.md sections 1-3 and in session-first-conversation-ses_ed8c.md (both at the repo root).

## Related Artifacts

### Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

  Refines the sub-decision on type definitions: "data-driven, not code-driven" became "either, per type".

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 5402a723-e5b3-470e-898a-cd19d35ca777: Type Identity and Versions: Full .NET Name with Major-Version Namespaces

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model
- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

## Pros and Cons

### Option 1: Bespoke system following the specmgr pattern

Pros: exact match for all stated constraints (generic typed model, first-class typed edges, git-native text, ABI/REST/MCP); hard referential integrity achievable at write time; data-driven schemas make new types a configuration change. Cons: full build and maintenance cost; no inherited query engine or ecosystem; every engineering concern (layout, locking, detection, diff quality) must be designed explicitly.

### Option 2: RDF/Turtle + SPARQL (rdflib / Oxigraph)

Pros: standards-based typed graph model with a real query language; text-serializable. Cons: clean diffs only under disciplined stable serialization; steeper learning curve; does not deliver the one-entity-per-record git workflow or the dedicated first-class edge entities with their own attribute schemas; no packaged REST+MCP+ABI governance.

### Option 3: Structurizr DSL (C4 model)

Pros: typed elements plus typed, directed relationships in pure text in git, off the shelf, with CLI/API. Cons: domain-locked to software/system architecture; not a generic, extensible node/edge model; no multi-surface (ABI/REST/MCP) governance of a mutable graph store.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-01 08:06:47.189+01:00 - Text rewritten to state the decision in force (GitHub issue #51)

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. The text above is rewritten to include the amendments recorded in the entries below, which are now part of the text: the core attributes of REQ 2026f706-e8cd-42c7-be67-db7746c16374, without `schema_version` and without a `directed` attribute (2026-12-31); the type definitions "JSON Schema or C# class per type, never both" of DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (2026-12-21, 15:55), which replaces the sentence "the rejection of code-driven per-type models stays valid" of the entry of 2026-12-21, 09:47; one line per entity in sharded files instead of one file per entity (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856); JsonSchema.Net as the validator; the current titles of the PRB and of GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde. Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision itself (a bespoke system, first-class edges, data-driven types) is unchanged.

### 2026-12-31 16:07:27.411+01:00 - Core attributes refined (FEAT feat-48-node-edge-spec, Task 140.110)

The core attribute set named in Context and Problem Statement above is refined by the owner answers to QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 (2026-12-28 to 2026-12-31): there is no `schema_version` (the version of a type is in its type string, DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105), and edges have no `directed` attribute (an edge is directed from src to dst unless its type is undirected, REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56). The current core set is in REQ 2026f706-e8cd-42c7-be67-db7746c16374: `id`, `type`, `name`, `description`, `category`, `status`, `labels`, `created`, `updated`, plus `files` for nodes and `src`, `dst` for edges; the line format is DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21. The decision of this DEC (bespoke system, first-class edges, data-driven types) is unchanged; the body above is as of acceptance.

### 2026-12-23 13:20:14.218+01:00 - Current title of the PRB (FEAT feat-22-spec-followup)

The PRB linked above was retitled in FEAT feat-22-spec-followup (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, item P1; term "edge"). The link line above is as of acceptance and is not changed; the current title is:

- PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control

On 2026-12-24 this entry was split out of the entry dated 2026-12-23 11:03:03 (review finding D8), to which it had first been added.

### 2026-12-23 11:03:03.773+01:00 - Current titles of linked documents (FEAT feat-22-spec-followup)

A linked document was retitled after acceptance (FEAT feat-4-spike-cmp, Phase 135). The link lines above are as of acceptance and are not changed; the current title is (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, item L1):

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

### 2026-12-21 15:55:22.000+01:00 - Sub-decision on type schemas refined by DEC 39d5bf8d

- The sub-decision "type schemas as data-driven JSON Schema files versus code-driven models per type" is refined by DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both (draft, from the REQ walkthrough with the owner on 2026-12-21; FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): "data-driven, not code-driven" becomes "either, per type". JSON types stay data-driven; a type that needs behaviour can be a C# class; one type is never defined both ways.
- The rest of this decision still holds: a bespoke system, and edges as first-class stored entities with referential integrity at write time.

### 2026-12-21 09:47:00.000+01:00 - Driver clarified after the perf spike; decision still holds

- The decision driver "every node and edge its own file" (Decision Drivers: "every node and edge must be a plain-text file diffable and reviewable with standard git tooling") is replaced by "one line per entity in sharded plain-text files", as decided in DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards (FEAT feat-4-spike-cmp, Task 130.110). The data stays plain text, diffable and reviewable with standard git tooling.
- The decision itself still holds: a bespoke system, edges as first-class stored entities, and data-driven JSON Schema type schemas.
- With DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10, the JSON Schema type schemas are validated with JsonSchema.Net (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). The rejected alternative "code-driven Pydantic models" is Python-specific context only; the rejection of code-driven per-type models stays valid.
- Kept by owner decision of 2026-12-21 with the body unchanged except this entry; the owner considered splitting this DEC into three DECs (build vs adopt, first-class edges, data-driven schemas) or retitling it, and chose to keep it.

### 2026-10-13 03:52:00.000+02:00 - Created

Decision recorded from the 2026-10-10/11 design discussion; all three options were weighed and option 1 confirmed by the user.
