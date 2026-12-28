---
classification: null
created: '2026-10-13T04:14:49.114+02:00'
id: 64d52fab-3260-4d96-aefe-a2e2aa4ad11f
status: draft
type: req
updated: '2026-12-24T23:03:53.749+01:00'
version: 1.0.0
---

# Similarity Search over Name and Description

GraphMgr shall support similarity search over the name and description of nodes and edges, optionally filtered by type, using embeddings computed by a local model; GraphMgr shall make no external API calls for embedding computation.

## Description

Each entity's name and description (REQ 2026f706-e8cd-42c7-be67-db7746c16374) is embedded with a small local model (fastembed / bge-small class, as in specmgr's own find_related and find_similar_text tools). Open for a later embedding design DEC: where the embeddings are stored (sqlite-vec presumes the optional SQL query index, REQ 74be7451-2b4a-4173-827f-098ccf795fe4, which can be switched off); whether they are rebuilt on every start or cached, a possible exception to "rebuild everything, persist nothing" (REQ 06f32855-c050-4fcd-8538-a3550ccff070); and whether the model runs through ONNX Runtime or a Python sidecar (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff). A rough inferred estimate, not measured: re-embedding 12 million entities at every start would take hours, not seconds. An external vector-DB service stays rejected as an inconsistent operational footprint.

## Characteristics

1. Functional Suitability
2. Performance Efficiency

## Level

SRS

## Priority

30

## Tags

- query
- embeddings
- similarity

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 5.7 and 6); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10

### Goals

- GOL a72b270f-2caf-4654-bf72-9dfa750f26ea: Support Multi-Hop and Similarity Queries of the Graph

### Risks

- RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding
- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; priority stays 30 (lower). Reason: the statement no longer fixes sqlite-vec in the same SQLite database, because the SQL query index is optional (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9) and the implementation is C# (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff); storage, rebuild or caching, and the model runtime are open for a later embedding design DEC. The links to DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 and DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff replace the link to the superseded DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Phase 135): RSK 8401d706-a3dd-4205-9675-f73daec6d144 is split. The cold-start cost of re-embedding all entities is now its own risk, RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding (open), linked under `### Risks`; the embedding design DEC must choose a persisted embedding cache keyed by content hash or a background build after ready. RSK 8401d706-a3dd-4205-9675-f73daec6d144 now covers the full rebuild of the object graph only (retitled "Cold-Start Degradation from Full Rebuild", closed). Statement unchanged.
- 2026-12-24 (FEAT feat-22-spec-followup, Task 167.140; review finding I2): pointer only, statement unchanged. The search design is open in [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26), with owner decisions of 2026-12-23: lexical search over name and description is the standard search; similarity search uses static embeddings (Model2Vec class), in-process, CPU only; a Python helper process is rejected; GPU support and transformer models (the "bge-small class" named in the Description) are deferred. The search DEC of issue #26 will revise this REQ.
