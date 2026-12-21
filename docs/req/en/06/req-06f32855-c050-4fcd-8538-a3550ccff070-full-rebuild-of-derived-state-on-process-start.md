---
classification: null
created: '2026-10-13T04:14:20.620+02:00'
id: 06f32855-c050-4fcd-8538-a3550ccff070
status: draft
type: req
updated: '2026-12-21T15:53:22.699+01:00'
version: 1.0.0
---

# Full Rebuild of Derived State on Process Start

WHEN the process starts, GraphMgr shall rebuild the in-memory object graph and the change-detection manifest from the text files from scratch before it reports ready, and, IF the optional SQL query index is enabled, shall fill that index from the object graph after it reports ready; GraphMgr shall not persist derived state across restarts.

## Description

This is the single consistency invariant for all derived state, "rebuild everything, persist nothing" (carried forward by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9): process start means a guaranteed-correct full resync. The parallel full rebuild of the objects reaches ready at s12m in 7.67 to 24.51 s, 0.13 to 0.41 of the T1 limit of 60 s, on all five host runs, and it is faster than loading the objects from a cache on every host run (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.5 and 6.5). The optional SQL query index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4) is filled in the background after ready, in about 49 to 74 s at s12m (inferred). Whether entities are validated before or after ready is set by the validation policy (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c). Embeddings are not part of this requirement; their rebuild or caching is open for the embedding design (REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f).

## Characteristics

1. Reliability
2. Flexibility

## Level

SRS

## Priority

20

## Tags

- change-detection
- cold-start

## Source

First design discussion 2026-10-10/11 (first-conversation.md sections 4.3, 5.7, and 6); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: Similarity Search over Name and Description

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

### Risks

- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild and Full Re-Embedding

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten. Reason: the in-memory object graph is rebuilt before ready and the optional SQL index is filled after ready (option B of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9); embeddings are removed from this requirement (see REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f); the validation policy is its own requirement (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c). The links to DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 replace the links to the superseded DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 and DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef. Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.
