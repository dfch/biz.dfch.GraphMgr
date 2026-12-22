---
classification: null
created: '2026-10-13T04:20:26.769+02:00'
id: 9afa4d28-7f6d-4978-a480-d4cf77b4f863
status: draft
type: vcr
updated: '2026-12-22T18:46:45.576+01:00'
version: 1.0.0
---

# Verification of Similarity Search over Name and Description

## Verifies

REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description

This record defines how the similarity-search capability is verified, as far as it is decidable before the embedding design: nearest-neighbour search over the name and description of nodes and edges, optionally filtered by type, with embeddings from a local model and no external API calls. Storage, rebuild or caching, and the model runtime of the embeddings are open and are not verified here.

## Coverage

partial

## Acceptance Criteria

### AC-001 (Test): Query text returns the semantically closest node as top-1

Given nodes with clearly distinguishable names and descriptions, a query text close to one node's description returns that node as the top result, with a higher score than the other results.

#### Test Steps

1. Create at least five nodes with distinct, topically separable names and descriptions through the core library.
2. Submit a similarity query whose text is close to one node's description, with K = 3.
3. Assert that the intended node is the top-1 result and that its score exceeds the scores of the other results.

### AC-002 (Test): Edges are searched as well as nodes

An edge whose name and description match the query text is returned.

#### Test Steps

1. Create two nodes and an edge between them whose description is close to a query text; give the nodes unrelated descriptions.
2. Submit the similarity query with K = 3 and no type filter.
3. Assert that the edge is the top-1 result.

### AC-003 (Test): The name alone is searched

An entity whose name matches the query text and whose description is empty or unrelated is found.

#### Test Steps

1. Create a node with a distinctive name and no description, and four nodes with unrelated names and descriptions.
2. Submit a similarity query with the distinctive name as text, K = 1.
3. Assert that the node is returned.

### AC-004 (Test): The type filter restricts the results to one type

A similarity query restricted to one type returns only entities of that type, in the same relative order as the unfiltered results restricted to that type.

#### Test Steps

1. Create entities of two types whose names and descriptions are all similar to the query text.
2. Submit the similarity query with K = 10 and no filter, then with a filter for one type.
3. Assert that every filtered result has the filtered type and that the filtered order equals the unfiltered order restricted to that type.

### AC-005 (Test): Embeddings are computed locally, with no external API calls

With no network route to outside the host, GraphMgr computes embeddings and answers similarity queries; a network trace shows no outbound connection during embedding computation.

#### Test Steps

1. Start GraphMgr in a network namespace without a route to outside the host, with the local model files present.
2. Create entities and submit a similarity query; assert that it is answered (AC-001 passes).
3. Repeat on a host with network access under a network trace; assert that no outbound connection is made while embeddings are computed.

## More Information

Coverage is partial: the statement is covered, but the detailed criteria wait for the embedding design DEC and RSK 37596920-945b-46e1-a92b-6dad019d6c15 (Cold-Start Cost of Re-Embedding). Open there and not verified here: where the embeddings are stored (sqlite-vec presumes the optional SQL query index, REQ 74be7451-2b4a-4173-827f-098ccf795fe4), whether they are rebuilt on every start or cached by content hash (an exception to REQ 06f32855-c050-4fcd-8538-a3550ccff070), how fast a changed name or description becomes searchable, the cold-start time with embeddings, and whether the model runs through ONNX Runtime or a Python sidecar (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff). The perf spike did not measure embeddings; the estimate of hours to re-embed 12 million entities is inferred, not measured.

Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (embedding storage and rebuild left open). Related REQs: REQ 2026f706-e8cd-42c7-be67-db7746c16374 (name and description), REQ 74be7451-2b4a-4173-827f-098ccf795fe4, REQ 06f32855-c050-4fcd-8538-a3550ccff070.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-22 18:45:01.229+01:00 - Updated to the rewritten REQ (FEAT feat-4-spike-cmp, Task 135.120)

Reduced to what is decidable for the rewritten REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f (REQ walkthrough of 2026-12-21; storage-neutral, embedding design deferred): sqlite-vec in the same SQLite database and the criterion on embeddings tracking content changes through the sync pipeline are removed; new criteria for edges, the name alone, and a run without a network route. Coverage stays partial; detailed criteria wait for the embedding design DEC and RSK 37596920-945b-46e1-a92b-6dad019d6c15.

### 2026-10-13 04:15:00.000+02:00 - Created

Verification case drafted from the accepted query-layer decision; coverage is none pending implementation.
