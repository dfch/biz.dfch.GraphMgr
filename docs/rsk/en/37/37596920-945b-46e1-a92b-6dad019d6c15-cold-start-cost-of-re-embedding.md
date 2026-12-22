---
classification: null
created: '2026-12-22T18:35:23.111+01:00'
id: 37596920-945b-46e1-a92b-6dad019d6c15
status: open
type: rsk
updated: '2026-12-22T20:53:25.310+01:00'
version: 1.0.0
---

# Cold-Start Cost of Re-Embedding

## Cause

Similarity search (REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f) needs an embedding of the name and description of every entity, computed by a local model. DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 keeps the invariant "rebuild everything, persist nothing" and rebuilds all derived state on every start. If the embeddings are also recomputed for all entities at every start, the cost is on the order of milliseconds per text on a CPU; at 12 million entities this is hours, not seconds. This is a rough inferred estimate; the perf spike did not measure embedding cost (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, section 8).

## Trigger

A restart of GraphMgr with a large store while similarity search is enabled.

## Consequence

Similarity search is not available for hours after the start, or, if the start waits for the embeddings, the start is blocked for hours.

## Scope

- Similarity search (embeddings)
- Operations (restarts, deploys, uptime)

## Initial Assessment

### Probability 4

### Impact 3

## Strategy

reduce

## Mitigation

The embedding design DEC (open, REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f) shall choose one of two options: (1) a persisted embedding cache keyed by content hash, as the explicit, documented exception to "rebuild everything, persist nothing" that RSK 8401d706-a3dd-4205-9675-f73daec6d144 already anticipated; or (2) a build of the embeddings in the background after ready, with similarity search reported as not ready until the build is complete. Measure the embedding cost per text and per store size at the start of the implementation.

## Residual Assessment

### Probability 2

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- performance
- cold-start
- embeddings
- scale

## Source

FEAT feat-4-spike-cmp, owner decision of 2026-12-22 (split of RSK 8401d706-a3dd-4205-9675-f73daec6d144).

## More Information

Split from RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild, which now covers only the full rebuild of the object graph and the manifest and is closed with the spike figures. Related artifacts:

- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start (the invariant "rebuild everything, persist nothing"; open question on the embedding computation in C#)
- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild

Reviewed by the owner on 2026-12-22 (FEAT feat-4-spike-cmp, RSK walkthrough, Task 135.130): kept as it is; assessments, strategy, mitigation and status unchanged.
