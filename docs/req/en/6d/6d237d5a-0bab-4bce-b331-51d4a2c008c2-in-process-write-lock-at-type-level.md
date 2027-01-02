---
classification: null
created: '2026-10-13T04:12:13.696+02:00'
id: 6d237d5a-0bab-4bce-b331-51d4a2c008c2
status: draft
type: req
updated: '2027-01-01T08:59:15.544+01:00'
version: 1.1.0
---

# Single Writer Lock

GraphMgr shall serialize all API writes, including every step of a cascade delete, every shard reload (by change detection, by a full sweep, and before an API write), and every exclusion of an entity by the background validation after ready with a single in-process write lock; reads shall not wait for that lock and shall see the state either before or after each complete write, reload or exclusion.

## Description

Type-level locking is wrong under DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, because a shard holds entities of many types: two writes of different types could rewrite the same shard at the same time, and one would be lost (DEC ad34e8d1-ba76-4176-affc-31f843d94961). A single writer also keeps a cascade delete (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7) from interleaving with other writes. At about 1 ms per write at shard width 3 (C# edge write p50 at s12m 0.627 to 1.20 ms; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.3) the ceiling is about 1 000 writes per second (inferred). Per-shard locking is a possible later upgrade. Shard reloads take the same lock: a reload that ran next to an API write to the same shard could lose the write or the external change (REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a), and a reload of an edge shard that ran next to the reload of a node shard could evaluate the dangling state of an edge against a node that is just being removed or restored (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6). A reload of one shard at s12m takes up to 879 ms (p99, TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 5.3); API writes wait for it, reads do not. How reads see a complete write or reload without taking the lock is decided at implementation (DEC ad34e8d1-ba76-4176-affc-31f843d94961).
Reads see a complete state because the writer uses copy-on-write: it never changes an object that readers can see, but builds a changed copy and then replaces the reference; entities are immutable after construction (owner decision of 2027-01-01, DEC ad34e8d1-ba76-4176-affc-31f843d94961).

## Characteristics

1. Performance Efficiency
2. Reliability

## Level

SRS

## Priority

20

## Tags

- concurrency
- locking

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` sections 3.4 and 6); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

### Decisions

- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "In-Process Write Lock at Type Level". Reason: a type-level lock allows lost updates when a shard holds entities of many types; a single in-process write lock serializes all writes, including the steps of a cascade delete, and reads do not wait. This corrects the carried-forward "type-level write lock" of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9; the previous basis DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 is superseded. Deciding DEC: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (draft, awaiting owner acceptance).
- 2026-12-22, owner decision (FEAT feat-4-spike-cmp, Phase 135): DEC ad34e8d1-ba76-4176-affc-31f843d94961 (Write Concurrency: Single Writer) was accepted on 2026-12-22. Statement unchanged.
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 169.140; review finding G2): statement extended to every shard reload (change detection, full sweep, reload before an API write); reads see the state before or after each complete write or reload. Reason: a reload that is not serialized with API writes and with other reloads can lose a write or an external change, or evaluate edges against a half-changed node set. Deciding DEC: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (single writer), refined in its `## Updates`.
- 2026-12-25, owner decision (FEAT feat-22-spec-followup, Task 161.120; fourth review G1): statement extended to the exclusion of an entity by the background validation of policy P-c (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c), which changes the graph, the read-only status of a shard and the dangling status of edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6) like a reload does.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 140.100): wording only: "dangling status" becomes "dangling state"; derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)).
- 2027-01-01, owner decision after the review of PR #52 (GitHub issue #51): Description only: readers see complete states through copy-on-write with immutable entities (DEC ad34e8d1-ba76-4176-affc-31f843d94961). The statement is unchanged.
