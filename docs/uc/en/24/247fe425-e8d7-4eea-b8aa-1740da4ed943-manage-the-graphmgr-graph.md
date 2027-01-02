---
classification: null
created: '2026-10-13T05:01:12.748+02:00'
id: 247fe425-e8d7-4eea-b8aa-1740da4ed943
status: draft
type: uc
updated: '2026-12-31T23:34:18.219+01:00'
version: 2.1.0
---

# Manage the GraphMgr Graph

## Characteristic Information

### Goal in Context

As a user or developer, I want to build, keep in sync, and explore a graph of typed nodes and edges in GraphMgr, so that the graph stays accurate, works with version control such as git, and is queryable through direct API writes, out-of-band edits, multi-hop traversal, and similarity search.

### Scope

GraphMgr as a whole (the write path of the core library, the out-of-band change detection, the in-memory graph with the optional read-only SQL query index, and the similarity search).

### Level

Summary

### Preconditions

- GraphMgr is running and has reported ready: the in-memory graph has been rebuilt from the shard files, and change detection is active.
- A type definition (JSON Schema or C# class) exists for each node and edge type in use.

### Success End Condition

- The graph's nodes and edges exist as lines in the shard files of the data directory and are reflected in the in-memory graph (and in the optional SQL query index); the user commits the data directory at stable states, if it is under version control.
- The graph can be queried by multi-hop traversal and by name and description similarity, and returns current, consistent results.

### Failed End Condition

- A write is rejected (validation failure, missing endpoint node, endpoint type not allowed, read-only shard) without changing any shard file or the in-memory graph.
- An invalid line from an out-of-band edit is excluded and reported, and only its shard becomes read-only for API writes; if an out-of-band edit removes, invalidates or retypes a node, its edges are kept as dangling edges, reported and not followed by traversals, and their shards stay writable. The rest of the graph stays available.
- A query reports the system, the SQL index or similarity search as not ready, rather than returning partial results silently, while it is being built.

### Primary Actor

User (or developer; through the core library, which is the .NET API, the REST API, the MCP server, a text editor, or git).

### Secondary Actors

- Filesystem (watch events and stat sweep, for out-of-band change detection)
- Optional SQL query index (read-only; ad-hoc queries)
- Local embedding model (run in-process; similarity search)

### Trigger

A user or developer wants to add to, change, or ask a question of the graph, through any of the supported access paths.

### Frequency

Continuous; this summary covers the system's dominant read and write workflows.

### Priority

Top

### Related Use Cases

- Subordinate: Create a Node and Wire Up Edges (UC 98135519-b97e-4df0-8386-45ee5a2fb66d)
- Subordinate: Edit Graph Data Outside the API (UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8)
- Subordinate: Query the Graph with a Multi-Hop Traversal (UC 7f0637c2-9989-4d06-b1de-7c8a402aa17b)
- Subordinate: Find Similar Nodes and Edges by Name and Description (UC 044b6e3d-fed2-4eaf-98c2-949ba2e6a0f7)

## Main Success Scenario

1. The user or developer creates a node and wires up its edges through the API (UC 98135519-b97e-4df0-8386-45ee5a2fb66d).
2. The developer may instead, or additionally, edit shard files directly on disk or bring changes in through git, outside the API (UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8).
3. GraphMgr's change detection reloads every externally changed shard into the in-memory graph and the optional SQL index, so both write paths converge to the same validated state.
4. The user queries the graph with a multi-hop traversal to answer reachability and dependency-closure questions (UC 7f0637c2-9989-4d06-b1de-7c8a402aa17b).
5. The user finds nodes or edges similar to a query by name and description, when exact identifiers are not known (UC 044b6e3d-fed2-4eaf-98c2-949ba2e6a0f7).
6. The user commits the data directory at a stable state, if it is under version control.
7. The user repeats any of steps 1, 2, 4, 5 or 6 as the graph and its usage evolve.

## Extensions

Each subordinate use case carries its own extensions and failure handling; see the referenced use cases for detail. At the summary level:

### Extension 1a. The write is rejected

1. GraphMgr returns a structured rejection (validation failure, missing endpoint node, endpoint type not allowed, or read-only shard) without changing any shard file.
2. The user or developer corrects the input (or fixes the read-only shard) and retries the applicable subordinate use case.

### Extension 2a. An out-of-band edit leaves invalid lines or dangling edges

1. GraphMgr excludes and reports each invalid line (including merge-conflict markers) and makes its shard read-only for API writes; a removed, invalid or retyped node makes its edges dangling, which are reported but do not lock their shards.
2. The developer fixes the invalid lines outside the API; change detection reloads the shard, and the shard is writable again. For dangling edges, the developer restores or fixes the node line outside the API, which makes the edges active again, or deletes the dangling edges, outside the API or through the API.

### Extension 4a. The user needs an ad-hoc SQL query and the SQL query index is disabled or not yet filled

1. GraphMgr reports the SQL query index as not enabled, or as not ready while it is being filled after start, instead of returning an empty result; traversals on the in-memory graph are available as soon as GraphMgr has reported ready.
2. The user retries after the fill, or uses a traversal (UC 7f0637c2-9989-4d06-b1de-7c8a402aa17b).

### Extension 5a. The embeddings are not yet available

1. GraphMgr reports similarity search as not ready, instead of returning an empty or partial result.
2. The user retries once the embeddings are available (UC 044b6e3d-fed2-4eaf-98c2-949ba2e6a0f7).

## Open Issues

- The search design (model, which entities are embedded, where the embeddings are kept, rebuild or cache) is open in issue #26 (see UC 044b6e3d-fed2-4eaf-98c2-949ba2e6a0f7).
- The query operations offered over REST and MCP are open in issue #27; authentication and network interfaces in issue #28; type evolution in issue #29 (type identity, versions and breaking changes are decided in DEC 5402a723-e5b3-470e-898a-cd19d35ca777, without `schema_version`).
- How a second GraphMgr process on the same data directory is prevented, on the same system or on another one, is open in issue #31.

## Related Information

### Notes

- This is a summary use case that encompasses the four GraphMgr use cases listed under Related Use Cases.
- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model
- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API
- GOL a72b270f-2caf-4654-bf72-9dfa750f26ea: Support Multi-Hop and Similarity Queries of the Graph
- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control
- REQ 1676df3d-7581-406f-8367-df24cb780bb6: Core Library as the Single Implementation
- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- Rewritten on 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items U14 and U15), aligned with the rewritten subordinate UCs: GraphMgr makes no git commits (the user commits at stable states); the in-memory graph with the optional SQL index instead of the SQLite and sqlite-vec layers; ready after the in-memory rebuild, the SQL index and the embeddings after ready; watches and a throttled sweep instead of a periodic poll; per-line instead of per-file isolation; type definitions by JSON Schema or C# class; the core library instead of the ABI; the decided open issues (dangling edges, read consistency, serialization format, index-file naming) dropped.
- Revised on 2026-12-23 after the feature review (FEAT feat-22-spec-followup, Phase 165): actor names harmonised; the former Extension 4a split into 4a (ad-hoc SQL index not available) and 5a (embeddings not available), matching the subordinate UCs; open issue for issue #31; current title of UC 044b6e3d.
- Revised on 2026-12-24 after the follow-up review (FEAT feat-22-spec-followup, Task 168.150): Failed End Condition and Extension 2a cover the cross-shard re-validation of edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): one out-of-band node change can make edge shards in other places read-only, and restoring the node line releases them.
- Revised on 2026-12-24, option B (FEAT feat-22-spec-followup, Task 169.160): Failed End Condition and Extension 2a describe dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), which do not lock their shards; Extension 2a also names deleting the dangling edges (third review I4).
- Revised on 2026-12-25 (FEAT feat-22-spec-followup, Task 161.150; fourth review D5): Extension 2a retitled to cover dangling edges, and its step 2 separates fixing invalid lines from handling dangling edges.
- Revised on 2026-12-31 (FEAT feat-48-node-edge-spec (Task 140.120)): Open Issues: `schema_version` is no longer a core attribute; type identity and versions are decided in DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105.
- Revised on 2026-12-31 (GitHub issue #51): Open Issues: DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 is superseded by DEC 5402a723-e5b3-470e-898a-cd19d35ca777, which also decides what counts as a breaking change.

### Assumptions

- The shard files in the data directory are the sole source of truth; the in-memory graph, the SQL index and the embeddings are derived and never authoritative.
- All API writes go through the core library; out-of-band edits do not, but change detection reloads and validates them with the same rules, so both paths converge to the same validated state.
