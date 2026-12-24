---
classification: null
created: '2026-10-13T04:24:19.548+02:00'
id: 044b6e3d-fed2-4eaf-98c2-949ba2e6a0f7
status: draft
type: uc
updated: '2026-12-24T23:04:18.770+01:00'
version: 1.0.0
---

# Find Similar Nodes and Edges by Name and Description

## Characteristic Information

### Goal in Context

As a user, I want to find nodes or edges that are semantically similar to a query (or to another entity), based on their name and description, so that I can discover related entities without knowing their exact identifiers or wording.

### Scope

GraphMgr similarity search (in the core library: the in-process computation of embeddings by a local model, the stored embeddings of the entities, the nearest-neighbour search, and the query surface through the core library, the REST API or the MCP server). The search design (model, which entities are embedded, where the embeddings are kept, rebuild or cache) is open in issue #26.

### Level

User Goal

### Preconditions

- GraphMgr has reported ready.

### Success End Condition

- The query returns the top-K most similar entities with similarity scores, optionally filtered by entity type.

### Failed End Condition

- If the embeddings are not yet available (for example while they are being built after start), the query surface reports similarity search as not ready rather than returning an empty or partial result silently.

### Primary Actor

User (through the core library, which is the .NET API, or through the REST API or the MCP server).

### Secondary Actors

- Local embedding model (run in-process by the core library; no external API calls, no separate helper process)

### Trigger

The user submits a similarity query (free text, or an existing entity to compare against), a K value, and an optional type filter.

### Frequency

Occasional; supporting discovery rather than the primary read workload.

## Main Success Scenario

1. The user submits a similarity query with free text, K, and an optional type filter.
2. GraphMgr embeds the query text with the local model.
3. GraphMgr runs a nearest-neighbour search over the stored embeddings.
4. GraphMgr applies the optional type filter and returns the top-K entities with their similarity scores.

## Extensions

### Extension 1a. The embeddings are not yet available

1. GraphMgr reports similarity search as not ready (for example while the embeddings are being built after start), instead of returning an empty or partial result.
2. The user retries once the embeddings are available.

### Extension 2a. The query references an existing entity instead of free text

1. GraphMgr reuses the entity's stored embedding instead of recomputing one.
2. Return to step 3.

### Extension 3a. An entity was written or reloaded after its embedding was computed

1. GraphMgr computes the embedding of the changed name and description before the entity is searched again.
2. Return to step 3.

## Open Issues

- The search design is open in issue #26 (owner decisions of 2026-12-23 recorded there: lexical search over name and description as the standard search; static embeddings for similarity search; no Python helper process; GPU support and transformer models deferred). Still to decide in a DEC: the model, whether REQ 64d52fab is narrowed to nodes only or to edges that have a description (it currently names nodes and edges, as this UC does), where the embeddings are kept, rebuilt at start or cached, and exact versus approximate nearest-neighbour search.

## Related Information

### Notes

- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity
- RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- Rewritten on 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items U10 and U11): storage-neutral wording instead of sqlite-vec in the shared SQLite database (the SQL index is optional, DEC d44f7a55); embeddings no longer part of the startup rebuild (REQ 06f32855); the embedding computation in-process in the core library; the open issues replaced by the pointer to issue #26; the link to the superseded DEC 4a3b078a replaced by DEC d44f7a55 and DEC 1b5181b9; RSK 8401d706 dropped (it covers only the rebuild of the object graph and is closed; owner decision of 2026-12-23).
- Revised on 2026-12-23 after the feature review (FEAT feat-22-spec-followup, Phase 165): title changed from "Find Similar Nodes by Name and Description" to match the goal and REQ 64d52fab (nodes and edges); actor names harmonised; the precondition "embeddings available" replaced by Extension 1a, so that the Failed End Condition is reachable; the open issue on which entities are embedded worded against the current REQ.

### Assumptions

- Every entity has a name and may have a description (REQ 2026f706); these feed the embedding.
- Embeddings are derived data, computed from name and description; whether they are rebuilt at start or cached is decided in the search design (issue #26).
