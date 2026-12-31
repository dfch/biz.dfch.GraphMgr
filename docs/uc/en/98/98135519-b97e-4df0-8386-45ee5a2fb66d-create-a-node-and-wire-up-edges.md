---
classification: null
created: '2026-10-13T04:28:22.762+02:00'
id: 98135519-b97e-4df0-8386-45ee5a2fb66d
status: draft
type: uc
updated: '2026-12-31T16:08:33.167+01:00'
version: 2.1.0
---

# Create a Node and Wire Up Edges

## Characteristic Information

### Goal in Context

As a user modeling a graph, I want to create a node of a given type and connect it to existing nodes with typed edges (directed unless their edge type is undirected), so that the relationships are stored in the data directory and immediately queryable.

### Scope

GraphMgr write path (in the core library, which is the .NET API, with REST and MCP as thin wrappers: validation against the type definition, the single write lock, and the sharded JSONL storage).

### Level

User Goal

### Preconditions

- A type definition for the requested node type and for each requested edge type exists, as a JSON Schema or as a C# class.
- GraphMgr has reported ready.
- The user can reach the core library directly or through the REST API or the MCP server.

### Success End Condition

- The node is one line in its shard file `nodes/<prefix>.jsonl`, and each requested edge is one line in its shard file `edges/<prefix>.jsonl`, where `<prefix>` is the first three characters of the entity's own id.
- The node and all edges are in the in-memory graph and are queryable at once; if the optional SQL query index is enabled, its rows are updated too.

### Failed End Condition

- A rejected write (validation failure, missing endpoint node, endpoint type not allowed, read-only shard) produces a structured rejection; no shard file is changed and the in-memory graph is unchanged.

### Primary Actor

User (through the core library, which is the .NET API, or through the REST API or the MCP server).

### Secondary Actors

- Optional SQL query index (receives the row update of each accepted write)

### Trigger

The user issues a create-node call followed by create-edge calls.

### Frequency

The dominant burst workflow: create node, wire up edges, fix mistakes.

### Priority

Top

## Main Success Scenario

1. The user requests node creation with a type, a name, an optional description, type-specific attribute values and, optionally, a list of file URIs (`files`; the content stays with the storage provider of the URI scheme and is not stored in the shard file).
2. GraphMgr takes the single write lock, validates the node against its type definition (JSON Schema, or C# class including its validation rules and hooks), allocates a UUID whose shard is writable (a caller-supplied id is ignored), sets `created` and `updated`, rewrites the node's shard file, updates the in-memory graph and, if enabled, the SQL index row, and releases the lock.
3. The user requests edges from the new node to existing nodes.
4. For each edge, GraphMgr takes the single write lock, validates that `src` and `dst` resolve to existing nodes and that their types are allowed by the edge type, validates the edge's attributes, allocates a UUID whose shard is writable, rewrites the edge's shard file, updates the in-memory graph and the optional SQL index row, and releases the lock.
5. The user queries the node and its edges and receives the written state.

## Extensions

### Extension 2a. No writable node shard is left

1. GraphMgr rejects the node write with a structured error saying that every node shard is read-only, and names the shards with invalid lines.
2. No shard file is changed.
3. The user (or an operator) fixes shards outside the API (UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8), and change detection reloads them without invalid lines.
4. Return to step 1.

### Extension 2b. The shard of the new node was changed outside the API since GraphMgr last read it

1. GraphMgr reloads that shard before it applies the node write, so that the external change is not lost.
2. Return to step 2.

### Extension 4a. A proposed edge references a node that does not exist

1. GraphMgr rejects the edge with a structured, non-raising error naming the unresolved endpoint.
2. No shard file is changed.
3. Return to step 3 for a corrected edge proposal.

### Extension 4b. The type of an endpoint node is not allowed by the edge type

1. GraphMgr rejects the edge with a structured error naming the endpoint and the allowed node types (`allowedSrcTypes` or `allowedDstTypes`).
2. No shard file is changed.
3. Return to step 3 for a corrected edge proposal.

### Extension 4c. No writable edge shard is left

1. GraphMgr rejects the edge write with a structured error saying that every edge shard is read-only, and names the shards with invalid lines.
2. No shard file is changed.
3. The user (or an operator) fixes shards outside the API (UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8), and change detection reloads them without invalid lines.
4. Return to step 3.

### Extension 4d. The shard of a new edge was changed outside the API since GraphMgr last read it

1. GraphMgr reloads that shard before it applies the edge write, so that the external change is not lost.
2. Return to step 4.

### Extension 5a. The user fixes a mistaken edge

1. The user deletes the edge through the API; GraphMgr removes its line by rewriting its shard.
2. The user creates the replacement edge; a type change, or a change of `src` or `dst`, is always delete plus create, never an in-place change.
3. Return to step 5.

## Open Issues

- None. The serialization format (one line of UTF-8 JSON per entity) and the storage layout (sharded JSONL) are decided by DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 and REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86; node index files no longer exist.

## Related Information

### Notes

- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56: Edge as First-Class Stored Entity
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86: Deterministic Plain-Text Storage of All Entities
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- Rewritten on 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items U1 to U5): git commit steps and git as secondary actor removed; sharded JSONL instead of node folders and edge files; write path through the core library, updating the in-memory graph and the optional SQL index, instead of change detection picking up the own write; type definition by JSON Schema or C# class; single writer lock instead of a type-level lock; links to the superseded REQ 427c23c8, REQ d851888c and DEC a6235507 replaced; both open issues closed as decided.
- Revised on 2026-12-23 after the feature review (FEAT feat-22-spec-followup, Phase 165): primary actor named "User"; attachment URIs in step 1 (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6); Extension 2a ends with a return instead of a combined fix-and-retry step; Extension 2b returns to step 2; the open single-writer enforcement (issue #31) in the Assumptions.
- Revised on 2026-12-24 after the follow-up review (FEAT feat-22-spec-followup, Task 168.130): Extensions 2a and 2b now cover the node write only; the edge write has its own Extensions 4c and 4d, which return to step 3 and step 4.
- Revised on 2026-12-24 (FEAT feat-22-spec-followup, Task 169.130; third review I1): GraphMgr allocates ids whose shard is writable and ignores caller-supplied ids (REQ 2026f706-e8cd-42c7-be67-db7746c16374), so Extensions 2a and 4c apply only when no writable shard is left.
- Revised on 2026-12-25 (FEAT feat-22-spec-followup, Task 161.150; fourth review S2): steps 2 and 4 name the lock "single write lock"; ids per REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (Id Allocation).
- Revised on 2026-12-31 (FEAT feat-48-node-edge-spec (Task 140.120)): the attribute `attachments` is now `files` (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6, "Files by URI"), and GraphMgr no longer sets `schema_version`, which is not a core attribute any more; the goal no longer says that edges are directed by default, because an edge is directed unless its type is undirected (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080, 1.0100, 7.0020).

### Assumptions

- Each write goes through the core library; the REST API and the MCP server add no logic of their own.
- All API writes and shard reloads are serialized by the single in-process write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2); reads do not wait for it and see the state before or after each complete write. Only one GraphMgr process writes to a data directory; how a second process on the same system or on another system is prevented is open in issue #31.
- GraphMgr makes no git commits; the user commits the data directory at stable states, if it is under version control at all.
