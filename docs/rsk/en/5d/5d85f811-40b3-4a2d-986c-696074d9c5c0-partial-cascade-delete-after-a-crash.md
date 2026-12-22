---
classification: null
created: '2026-12-22T20:53:56.345+01:00'
id: 5d85f811-40b3-4a2d-986c-696074d9c5c0
status: accepted
type: rsk
updated: '2026-12-22T20:54:02.295+01:00'
version: 1.0.0
---

# Partial Cascade Delete after a Crash

## Cause

A cascade delete (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7) removes a node and its edges and rewrites many shard files. The rewrite is not atomic across files: each shard is replaced on its own. Writes run under the single writer lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, DEC ad34e8d1-ba76-4176-affc-31f843d94961), which serialises them but does not make a multi-shard write atomic.

## Trigger

The process or the host crashes while a cascade delete is rewriting its shards.

## Consequence

The node stays with fewer edges than before: some of its edges are deleted, the node and the other edges remain. Because the edges are deleted first and the node last, no dangling edges result.

## Scope

- Write path (cascade delete)
- Graph data integrity

## Initial Assessment

### Probability 1

### Impact 2

## Strategy

accept

## Mitigation

None. The owner accepted the risk on 2026-12-21; the edges-first order prevents dangling edges.

## Residual Assessment

### Probability 1

### Impact 2

## Owner

Development lead (to be assigned).

## Tags

- reliability
- data-integrity
- write-path

## Source

FEAT feat-4-spike-cmp, RSK walkthrough with the owner on 2026-12-22

## More Information

Related artifacts:

- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
