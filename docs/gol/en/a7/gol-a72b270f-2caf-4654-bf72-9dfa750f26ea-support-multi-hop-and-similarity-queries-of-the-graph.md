---
classification: null
created: '2026-10-13T03:49:45.243+02:00'
id: a72b270f-2caf-4654-bf72-9dfa750f26ea
status: draft
type: gol
updated: '2026-12-23T13:19:10.500+01:00'
version: 1.0.0
---

# Support Multi-Hop and Similarity Queries of the Graph

GraphMgr answers graph traversals beyond direct-neighbour lookups (multi-hop) and search over the name and description of nodes and edges, including semantic similarity search, from the graph it holds in memory.

## Description

Text files alone are weak at multi-hop queries, so GraphMgr loads the shard files into an in-memory graph and keeps it in step with change detection (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). Traversals run on that graph (REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa); an optional, read-only SQL query index serves ad-hoc queries (REQ 74be7451-2b4a-4173-827f-098ccf795fe4). Search over name and description uses a local model and no external API calls (REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f); its design is open in issue #26 (owner decisions of 2026-12-23: lexical search as the standard search, static embeddings for similarity search).

## Priority

20

## Tags

- query
- multi-hop
- similarity

## Source

Clarification answers in session ses_ed8c0da78ffeLB78W5hsXJNOor (multi-hop preferred; in-memory query structure with change detection); vector search requirement recorded in `docs/history/first-conversation.md` sections 2 and 5.7; rewritten on 2026-12-23 (FEAT feat-22-spec-followup).

## Related Artifacts

### Requirements

- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

## More Information

Raises PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a: Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control.

## Notes

- 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d item G3): rewritten in place; title unchanged. Reason: multi-hop runs on the in-memory graph, not on an in-memory SQLite index with WITH RECURSIVE, and SQL is an optional read-only ad-hoc index (DEC d44f7a55, REQ 82eed120, REQ 74be7451); the search design is open in issue #26. Source path `docs/history/` added; Related Artifacts added; PRB link with its current title.
