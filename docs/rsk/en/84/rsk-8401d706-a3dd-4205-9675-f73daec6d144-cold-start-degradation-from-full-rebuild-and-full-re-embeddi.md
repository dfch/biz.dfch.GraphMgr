---
classification: null
created: '2026-10-13T04:03:16.781+02:00'
id: 8401d706-a3dd-4205-9675-f73daec6d144
status: closed
type: rsk
updated: '2026-12-23T13:26:35.759+01:00'
version: 1.0.0
---

# Cold-Start Degradation from Full Rebuild

## Cause

On every start GraphMgr rebuilds the in-memory object graph and the change-detection manifest from the shard files, with no cache (REQ 06f32855-c050-4fcd-8538-a3550ccff070, DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). Under the default validation policy P-a, all entities are validated before ready (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c). The optional SQL query index (REQ 74be7451-2b4a-4173-827f-098ccf795fe4) is filled after ready and no longer delays the start.

## Trigger

The store grows (for example to 12 million entities) and the process restarts for a deploy, an update, or after a crash.

## Consequence

Start-up time grows with the store size. GraphMgr does not serve queries until the rebuild (and, under P-a, the validation) is complete.

## Scope

- Start-up (in-memory object graph and change-detection manifest)
- Operations (deploys, uptime, maintenance windows)

## Initial Assessment

### Probability 3

### Impact 3

## Strategy

reduce

## Mitigation

Measured in the perf spike (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, sections 5.5 and 6.5): with the parallel loader `cs par` (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9) GraphMgr is ready at s12m (12 million entities) in about 8 to 25 s (7.67 s on `jsys0` to 24.51 s on `jsys1`), 0.13 to 0.41 of the T1 limit of 60 s, on all five host runs; 8 workers are enough. With validation of all entities before ready (P-a, M1b `cs par jsonschema-net`, warm) the start at s12m takes 18.41 to 53.89 s, up to 0.90 of the limit on `jsys1` (thin; a virtual machine with a slow cold page cache); the policy P-c reaches ready as without validation and validates in the background. The SQL index is filled after ready in about 49 to 74 s at s12m and delays only the availability of SQL queries, not the start. The full rebuild is faster than loading the objects from a cache on every host run (M6c-o 1.45 to 6.07 times slower than `cs par`), so the invariant "rebuild everything, persist nothing" is kept.

## Residual Assessment

### Probability 1

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- performance
- cold-start
- scale

## Source

First design discussion, 2026-10-10/11 (`docs/history/first-conversation.md` sections 4.3 and 5.7); refocused and closed in FEAT feat-4-spike-cmp, owner decision of 2026-12-22.

## More Information

See DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start, which replaces the superseded DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 as the basis of this risk.

Split on 2026-12-22 (FEAT feat-4-spike-cmp, owner decision): this risk formerly also covered the full re-embedding of all entities on every start ("Cold-Start Degradation from Full Rebuild and Full Re-Embedding"). That part is now RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding, which stays open. The anticipated exception, a persistent embedding cache keyed by content hash as an explicit, documented exception to "persist nothing", is carried into that risk. This risk now covers the full rebuild of the object graph and the manifest only, and is closed: the spike measured it within the T1 limit on all five host runs.
