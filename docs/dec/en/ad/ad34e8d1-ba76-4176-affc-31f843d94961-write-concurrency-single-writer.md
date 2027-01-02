---
classification: null
created: '2026-12-21T15:48:02.367+01:00'
id: ad34e8d1-ba76-4176-affc-31f843d94961
status: accepted
type: dec
updated: '2027-01-02T09:41:55.625+01:00'
version: 1.1.0
---

# Write Concurrency: Single Writer

## Context and Problem Statement

DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 chose an in-process write lock at type-level granularity, with the premise of one file per entity. DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 carried the type-level lock forward as the starting point and left a finer granularity open. Under DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 an entity is stored as one line of a shard file chosen by the first three characters of its own id, so one shard holds entities of many types, and every write rewrites the whole shard. Two writes of different types that hold different type locks can then rewrite the same shard at the same time, and one of them is lost. A cascade delete (delete the edges of a node, then the node) also touches many shards in one operation. In the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110) the owner decided the write concurrency again.

## Decision Drivers

- No lost updates when a shard is rewritten (the shard holds entities of many types).
- A cascade delete must not interleave with other writes.
- Reads must not wait for writes, and must see complete writes only.
- Write throughput: a single write at shard width 3 takes about 1 ms (C# edge write p50 at s12m 0.627 to 1.20 ms; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.3, from C# RESULTS 6.7).
- Simplicity of the first implementation.

## Considered Options

(1) A single in-process write lock for all writes. (2) Per-shard locks. (3) Type-level locks, as carried forward by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9. The pros and cons are below.

## Decision Outcome

Option 1 is chosen (owner decision of 2026-12-21): GraphMgr serializes all API writes, including every step of a cascade delete, with a single in-process write lock. The same lock also serializes every shard reload, by change detection, by a full sweep, and before an API write, together with the API writes (owner decision of 2026-12-24, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2), because an unserialized reload can lose an API write or an external change, or evaluate the dangling state of edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6) against a half-changed node set. Reads do not take that lock and see the state either before or after each complete write or reload. The mechanism is copy-on-write (owner decision of 2027-01-01): the writer never changes an object that readers can see; it builds a changed copy, validates it, writes the shard, and then replaces the reference, also in the in-memory indexes. Entities are immutable after construction, and this is enforced (owner decision of 2027-01-02): every property of the built-in types `Node` and `Edge` has an init accessor; a C# entity type with a public property whose setter is not init-only stops start-up (REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff); the classes that GraphMgr generates for JSON types have init accessors only. So a published entity cannot be changed; readers get entities through the getter-only interfaces `IEntity`, `INode` and `IEdge` (QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0080). A read lock was rejected, because reads must not wait for writes. How a changed copy is built (for example a copy constructor or a round trip through the line) and how the indexes are replaced are decided at implementation (owner decision of 2027-01-02). Per-shard locks are the upgrade path if the throughput of a single writer is not sufficient.

- Derived states: the states that GraphMgr derives for entities and shards are named `dangling`, `readOnly` and `missingType` and are never called "status"; "status" means only the stored core attribute of REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2 (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090).

- Throughput ceiling, inferred: at about 1 ms per write (C# edge write p50 at s12m, width 3, 0.627 to 1.20 ms; comparison 6.3) a single writer allows about 1 000 writes per second. Not measured as a sustained write load.
- Type-level locks are rejected: a shard holds entities of many types, so type-level locks allow two concurrent rewrites of the same shard and lost updates.

### Consequences

- This DEC corrects the carried-forward "type-level write lock" of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (`## More Information`, "Carried forward from DEC 4a3b078a" and "Open questions"); the rest of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 stays valid.
- A cascade delete is one write under the lock, so no other write sees a half-done cascade; a crash during a cascade can still leave a partial result on disk (accepted risk, REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7).
- Hooks of C# types (DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d) run under the lock and add to the write time; because entities are immutable, a hook returns a changed copy of the entity or rejects the write; a copy that changes `id`, `type`, `created`, `src` or `dst` makes the write fail (owner decision of 2027-01-02).
- Copy-on-write costs one new object per written entity; at the single writer's ceiling of about 1 000 writes per second this is small. Readers may hold an old object until they drop it.
- An upgrade to per-shard locks needs a rule for writes that touch more than one shard (for example a cascade delete); this is not decided here.

### Confirmation

Owner acceptance of this DEC (given on 2026-12-22, FEAT feat-4-spike-cmp). At implementation: the write throughput under a sustained write load and with concurrent reads (not measured by the spike; comparison 8).

## Roles and Responsibilities

### Accountable

The project owner, who decided this question in the REQ walkthrough of 2026-12-21.

### Responsible

- The GraphMgr development team (the implementation).

### Consulted

- The REQ walkthrough of FEAT feat-4-spike-cmp (Task 135.100).

### Informed

- All future maintainers of the GraphMgr specification documents.

## Tags

- concurrency
- locking
- write-path

## Source

Owner decision in the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110).

## Related Artifacts

### Requirements

- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7: Cascade Delete
- REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a: No Lost Updates on Shard Rewrite
- REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff: C# Types
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2: Category, Status and Labels

### Decisions

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

  Corrected by this DEC: its carried-forward "type-level write lock" is replaced by a single writer.

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both

## Pros and Cons

### Option 1: single in-process write lock (chosen)

Pros: no lost updates, whatever the shard and type; a cascade delete needs no lock ordering; simple to implement and to reason about. Cons: writes do not run in parallel; the ceiling is about 1 000 writes per second at about 1 ms per write (inferred, comparison 6.3); a slow hook delays all writes.

### Option 2: per-shard locks

Pros: writes to different shards run in parallel (up to 4 096 shards per kind at width 3). Cons: writes that touch more than one shard (a cascade delete, an edge write that checks its endpoints) need a lock order to avoid deadlocks; more complex. Kept as the upgrade path.

### Option 3: type-level locks

Rejected: a shard holds entities of many types (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), so two writes of different types can rewrite the same shard at the same time, and one write is lost.

## More Information

### References

- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison (single write at width 3, section 6.3).
- TXT ee74c211-60b0-43e3-9640-cb034b488cb3: Perf Spike: Results (C# / .NET 10) (edge write p50, section 6.7).
- FEAT feat-4-spike-cmp: Perf Spike: Comparison and Decisions (REQ walkthrough, Decisions Made of 2026-12-21).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-02 09:41:47.934+01:00 - Log corrected (GitHub issue #51)

The entry dated 2027-01-01 08:53:56.175 below was written on 2027-01-02, with the time of the change it records: that change had first been added, on 2027-01-01, to the entry dated 2027-01-01 08:06:47.189, which is restored to its original text (second review of PR #52). The text above is unchanged.

### 2027-01-02 08:52:26.968+01:00 - Enforced immutability, copy mechanism and hook copies (GitHub issue #51)

Owner decisions of 2027-01-02 (second review of PR #52), worked into Decision Outcome and Consequences above: immutability is enforced also for custom types (a C# entity type with a setter that is not init-only stops start-up; generated classes of JSON types are init-only); how a changed copy is built is decided at implementation; a hook copy that changes an immutable attribute makes the write fail.

### 2027-01-01 08:53:56.175+01:00 - Copy-on-write with immutable entities (GitHub issue #51)

Owner decision of 2027-01-01 (review of PR #52), worked into Decision Outcome and Consequences above: the reader/writer mechanism is copy-on-write with immutable entities (init accessors in `Node` and `Edge`); a read lock is rejected; a hook returns a changed copy; the cost of the copies.

### 2027-01-01 08:06:47.189+01:00 - Text rewritten to state the decision in force (GitHub issue #51)

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Decision Outcome and Related Artifacts above are rewritten to include the amendments recorded in the entries below: shard reloads under the same lock (2026-12-24) and the names of the derived states (2026-12-31). Also stated: the reader/writer mechanism of the owner answer to QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0080 (2026-12-31), which the text had left to implementation. Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. Option 1 stays the decision.

### 2026-12-31 16:07:27.411+01:00 - Wording of the derived states (FEAT feat-48-node-edge-spec, Task 140.110)

The derived states of entities and shards are named `dangling`, `readOnly` and `missingType` and are never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)): "status" now means only the stored core attribute of REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2. Where the text above and its earlier Updates entries say "dangling status", read "dangling state". The body above is as of acceptance.

### 2026-12-24 23:50:10.000+01:00 - Shard reloads under the same lock (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed. Refinement by owner decision of 2026-12-24 (FEAT feat-22-spec-followup, Task 169.140; review finding G2): the single in-process write lock serializes every shard reload (by change detection, by a full sweep, and before an API write) together with the API writes, and reads see the state before or after each complete write or reload (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock). Reason: an unserialized reload can lose an API write or an external change, or evaluate the dangling status of edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges) against a half-changed node set. Reads still take no lock; the mechanism stays decided at implementation.

### 2026-12-22 18:34:45.000+01:00 - Accepted

Accepted by the owner on 2026-12-22 (FEAT feat-4-spike-cmp).

### 2026-12-21 15:47:12.000+01:00 - Created

Drafted from the owner decision in the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110); corrects the carried-forward type-level write lock of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9; awaiting owner acceptance.
