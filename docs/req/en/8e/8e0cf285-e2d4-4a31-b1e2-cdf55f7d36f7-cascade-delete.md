---
classification: null
created: '2026-12-21T15:49:28.868+01:00'
id: 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7
status: draft
type: req
updated: '2027-01-02T08:51:05.260+01:00'
version: 1.1.0
---

# Cascade Delete

WHEN a node is deleted through the API, GraphMgr shall first delete every edge whose src or dst is that node and then the node, shall report the deleted edges, and shall offer a dry run that reports them without deleting; IF any affected shard is read-only, or the node or any affected edge is an entity whose type does not resolve, THEN GraphMgr shall reject the whole delete before removing anything.

## Description

The edges go first, so that no API delete leaves an edge that references a missing node (REQ c7f59a15-31f8-4f10-adc4-becd73deb675). The whole cascade is one write under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, DEC ad34e8d1-ba76-4176-affc-31f843d94961), so no other write sees a half-done cascade. A shard is read-only while it contains invalid lines (REQ d20e1a61-7dad-4978-812b-53f35287acf4); the check of all affected shards before the first removal keeps a cascade from stopping half-way for that reason. Dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6) are in the in-memory graph, so the cascade finds and deletes them like any other edge, unless an edge's own type does not resolve, in which case the whole delete is rejected (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0); an edge line that is an invalid line is not an entity, and its shard is read-only anyway.

A crash during a cascade can leave the node with fewer edges on disk than before, but never a dangling edge, because the edges are deleted first. The owner accepted this risk on 2026-12-21.

## Characteristics

1. Functional Suitability
2. Reliability

## Level

SRS

## Priority

10

## Tags

- data-model
- integrity
- delete

## Source

FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21

## Related Artifacts

### Requirements

- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ 2026f706-e8cd-42c7-be67-db7746c16374: Typed Entity

### Decisions

- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

### Goals

- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): created. Reason: referential integrity at edge write time (REQ c7f59a15-31f8-4f10-adc4-becd73deb675) needs a defined node delete; the owner accepted the risk of a partial cascade after a crash. Deciding DECs: DEC ad34e8d1-ba76-4176-affc-31f843d94961 (single writer) and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (read-only shards).
- 2026-12-24 (FEAT feat-22-spec-followup, Task 169.150; third review G3): Description only, statement unchanged. The cascade also deletes dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), which are in the in-memory graph.
- 2026-12-25 (FEAT feat-22-spec-followup, Task 161.140; fourth review D4): Description only, statement unchanged. "No edge ever references a missing node" qualified to API deletes; edits outside the API can still leave dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
- 2027-01-01, owner decision after the review of PR #52 (GitHub issue #51): statement changed: the whole delete is also rejected when the node or any affected edge is an entity whose type does not resolve, because such an entity cannot be deleted, neither directly nor through a cascade (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040).
- 2027-01-02 (GitHub issue #51, second review of PR #52): Description only: the cascade does not delete a dangling edge whose own type does not resolve; the whole delete is rejected (REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0). The statement is unchanged.
