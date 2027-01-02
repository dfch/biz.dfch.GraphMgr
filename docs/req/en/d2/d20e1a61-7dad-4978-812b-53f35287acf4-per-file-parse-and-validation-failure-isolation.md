---
classification: null
created: '2026-10-13T04:14:06.574+02:00'
id: d20e1a61-7dad-4978-812b-53f35287acf4
status: draft
type: req
updated: '2027-01-02T08:51:05.594+01:00'
version: 1.1.0
---

# Per-Line Parse and Validation Failure Isolation

IF a line of a shard file fails to parse, fails validation against its type, lies in the wrong shard, or duplicates an existing id, THEN GraphMgr shall exclude that entity from the in-memory graph, report the line, continue loading all other lines and shards, and treat that shard as read-only for API writes until a later detected change of the shard leaves it without invalid lines.

## Description

Hand edits and git operations outside the API can leave invalid lines (REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132); merge-conflict markers are invalid lines. A line also fails validation when it has a top-level property that is neither a core attribute nor declared by the entity's type, when it holds a `null` value for a core attribute, or when it holds `"category":""` (DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21, REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2); for an entity whose type does not resolve, its properties cannot be checked. A line that is valid but not in the canonical form of DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (other key order, white space, a default value written out) is not an invalid line; it is loaded and kept as it is. Failure isolation is per line, and a shard that contains invalid lines is read-only for the API until it is fixed (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, S7), so that an API rewrite of the shard cannot silently drop the invalid lines. No process crash results. Under the validation policy P-c (REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c) an entity can be excluded after ready, when the background validation finds it invalid; the owner accepted this on 2026-12-21. A delete of a node whose cascade touches a read-only shard is rejected as a whole (REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7). These are local failures: each can be decided from the line and its own shard. An otherwise valid edge whose `src` or `dst` does not resolve to a valid node, or whose endpoint node type is not allowed, depends on node lines in other shards; it is not an invalid line but a dangling edge, which stays loaded and does not make its shard read-only (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
A line of an entity whose type does not resolve is not an invalid line as long as the built-in `Node` or `Edge` can read it: the entity is loaded, marked `missingType`, and is read-only by itself; its shard stays writable, and its line is written back unchanged. If the built-in type cannot read the line, it is an invalid line under this REQ (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0).

## Characteristics

1. Reliability

## Level

SRS

## Priority

10

## Tags

- change-detection
- reliability
- validation

## Source

First design discussion 2026-10-10/11 (`docs/history/first-conversation.md` section 4.3); rewritten in the REQ walkthrough with the owner on 2026-12-21 (FEAT feat-4-spike-cmp).

## Related Artifacts

### Requirements

- REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132: Tolerance of Out-of-Band Manual Edits and Git Operations
- REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c: Validation Policy
- REQ c7f59a15-31f8-4f10-adc4-becd73deb675: Referential Integrity at Edge Write Time
- REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816: Edge Type Endpoint Constraints
- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges

### Decisions

- DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21: Stored Line Format of Nodes and Edges
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Risks

- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Notes

- 2026-12-21, REQ walkthrough with the owner (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): rewritten; title changed from "Per-File Parse and Validation Failure Isolation". Reason: with sharded JSONL an entity is a line, not a file; isolation is per line with a read-only shard until fixed (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5), which replaces the per-file isolation of the superseded DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef; the list of invalid-line conditions now also covers the wrong shard, duplicate ids, missing endpoint nodes and endpoint type constraints. Deciding DEC: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5.
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 167.100; review finding D4): statement extended. A node change, through the API or by a shard reload, re-validates the edge lines that reference that node in any shard, and the re-validation can release an edge shard. Reason: without it, an edge to a node deleted out of band was found only when its own shard was next reloaded, and restoring the node did not release the edge shard until that shard changed. Deciding: owner decision of 2026-12-24; consistent with DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (failure isolation per line).
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 168.110; review findings S1 and E2): the WHEN clause of the entry above was moved into its own REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6 (Cross-Shard Edge Re-Validation on Node Change), limited to the reload path; this statement keeps only the release by re-validation. Reason: one requirement per statement, and API callers cannot choose node ids, so the API path needs no re-validation.
- 2026-12-24, owner decision (FEAT feat-22-spec-followup, Task 169.110; option B): statement limited to local failures; the edge conditions (missing endpoint node, endpoint constraint violated) and the release by re-validation are removed. Such edges are dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6): they stay loaded, and their shards stay writable. This reverses the part of the owner decision of 2026-12-22 (RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd) that made them invalid lines. Reason: a failure that depends on other files should not lock a shard that nobody touched.
- 2026-12-31, FEAT feat-48-node-edge-spec (Task 130.140), from QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 5.0010 and 1.0020: Description: an unknown top-level property, a `null` value for a core attribute and `"category":""` are validation failures; a valid but non-canonical line is not an invalid line. The statement is unchanged. Deciding DEC: DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21.
- 2027-01-01, owner decision after the review of PR #52 (GitHub issue #51): Description only: a line of an entity whose type does not resolve is not an invalid line while the built-in type can read it; the entity is read-only by itself, not its shard (DEC 5402a723-e5b3-470e-898a-cd19d35ca777, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040). The statement is unchanged.
- 2027-01-02 (GitHub issue #51, second review of PR #52): Description only: cites REQ d7f2038c-4126-43b6-94d8-5873fb4f1ce0. The statement is unchanged.
