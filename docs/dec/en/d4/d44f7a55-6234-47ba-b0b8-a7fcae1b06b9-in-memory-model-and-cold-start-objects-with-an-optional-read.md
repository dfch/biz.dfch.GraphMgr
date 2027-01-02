---
classification: null
created: '2026-12-20T22:11:01.722+01:00'
id: d44f7a55-6234-47ba-b0b8-a7fcae1b06b9
status: accepted
type: dec
updated: '2027-01-01T08:54:47.523+01:00'
version: 1.1.0
---

# In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

## Context and Problem Statement

The text files (sharded JSONL, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856) are the only source of truth. At runtime GraphMgr holds the graph in memory and needs a query layer for neighbour and 2-hop queries, ad-hoc queries and, later, similarity search. DEC 4a3b078a chose a derived SQLite index rebuilt on every start, with one git commit per API write. The redesign raised two questions that the perf spike measured: which in-memory model to use (question D2: (a) objects only, (b) hybrid objects plus a SQLite index, (c) SQLite only; each SQLite model `:memory:` or file), and how to start (question D5: a full rebuild on every start or an incremental cache, per model, including the schema-validation library and policy).

The GraphMgr storage redesign of the 2026-12-13 design discussion (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, files (then called attachments) in separate storage providers) left six questions (D1 to D6) open. The perf spike measured them: FEAT feat-3-spike-base ([issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3)) provided the shared base and the git benchmark M7, FEAT feat-1-spike-cs ([issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1)) the C# / .NET 10 measurements, FEAT feat-2-spike-py ([issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2)) the Python 3.14 measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2`. FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) compared all results in TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, and the owner decided each question on 2026-12-20 (FEAT feat-4-spike-cmp, Decisions Made of 2026-12-20 16:50). The result records and the four TXTs are tagged `spike-perf-results`.

There is no single target host run (owner decision of 2026-12-20). GraphMgr may run on all five measured host runs and on other systems; the five host runs are reference classes: `nxt` (24 logical CPUs, the owner's workstation), `nxt-w8` (`nxt` with 8 workers), `jsys0` (120 logical CPUs, shared with other users), `jsys1` (72 logical CPUs, virtual machine) and `dgx2` (aarch64, 20 cores of two kinds, dedicated). This decision holds on all five host runs; the figures below give the range over the host runs and, where relevant, the weakest host run with its reason. Systems unlike the five host runs are an extrapolation (comparison 5.5).

How to read the figures: sizes s1m and s12m hold 1 million and 12 million entities (synthetic data, node-to-edge ratios 1:3, 1:5 and 1:10); widths 2 and 3 are the shard widths in hex characters. T1 to T7 are the spike thresholds (`spike/perf/README.md` section 14; decision criteria, not gates): T1 cold start until queries work (10 s at s1m, 60 s at s12m), T2 memory after load (2 GiB, 16 GiB), T3 single write p99 without fsync (20 ms, 50 ms), T4 neighbour query p99 (1 ms, 5 ms), T5 2-hop query p99 (50 ms, 500 ms), T6 stat sweep over all shards before a read (2 ms), T7 `git status` and `git add -A` plus `git commit` after 100 changes (2 s / 10 s at s1m, 5 s / 30 s at s12m). "value / limit" above 1.00 is a fail. Every number is a median over the runs and is taken from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d ("comparison" below, with its section number); statements of a cause are labelled inferred or hypothesis, as in the comparison.

## Decision Drivers

- T1 cold start until queries work, T2 memory after load, T3 single write, T4 and T5 query latency, judged per D2 model on all five host runs at shard width 3 (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
- One source of truth and one write path: the core library is the single write path (ABI); REST and MCP are thin wrappers (AGENTS.md "Planned architecture"); validation and referential integrity are enforced on write (DEC 2c4a32c5).
- SQL for ad-hoc queries and a home for sqlite-vec embeddings (DEC 4a3b078a).
- One consistency invariant for derived state: "rebuild everything, persist nothing" (DEC 4a3b078a).
- Validation cost at start, weighed without a threshold (FEAT feat-4-spike-cmp REQ-003).
- The implementation language C# / .NET 10 (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff).

## Considered Options

D2: (a) objects only; (b) hybrid, objects plus a SQLite index built before ready, `:memory:` or file; (c) SQLite only, `:memory:` or file; and, decided by the owner on 2026-12-20, option B: model (a) plus an optional, switchable, read-only SQLite `:memory:` index filled in the background after ready. A variant with SQL as the write path and triggers that write the shards was also considered and rejected. D5: a full rebuild on every start, or an incremental cache (M6c for the SQLite models; M6c-o, objects loaded from a SQLite cache); for validation JsonSchema.Net and NJsonSchema, and the validation policies P-a (validate all before ready) and P-c (validate on write and reload, full validation in the background). The pros and cons are below and in comparison 6.2 and 6.5.

## Decision Outcome

GraphMgr holds the graph as objects in memory (model (a)) and adds an optional, switchable, read-only SQLite `:memory:` query index (option B, owner decision of 2026-12-20); it rebuilds the objects from the shard files in parallel on every start, with no cache, and validates with JsonSchema.Net under a configurable validation policy whose default is P-a (validate all entities before ready) and whose alternative is P-c (validate on write and on reload, plus a full validation in the background after ready); both policies are implemented. This holds on all five host runs: ready is reached as fast as model (a) (`cs par` 0.13 to 0.41 of the T1 limit at s12m), the API queries run on the objects and pass T4 and T5 as (a), and the full parallel rebuild is faster than loading the objects from a cache on every host run.

- Single write path. Only the core library writes the index. Write order: validate, rewrite the shard, update the objects, update the SQL row. SQL is never a write path, and there are no triggers.
- Filled in the background after ready. The ready time is that of (a); SQL queries become available when the fill is done.
- Read-only query connection: `PRAGMA query_only`; if clients may send arbitrary SQL, also an authorizer that denies PRAGMA, ATTACH and writes (through SQLitePCLRaw, to be verified at implementation), and a progress handler or timeout against runaway queries.
- Queries: the API queries (neighbours, 2-hop) run on the objects; SQL serves ad-hoc queries.
- Change detection (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5): a reload of a changed shard also updates that shard's rows in the index.
- Switchable: with the index switched off, memory is that of (a); with it switched on, plan for objects plus index.
- Validation policy: a configuration setting. P-a (default): validate all entities before ready. P-c: validate on write and on the reload of changed shards, plus a full validation in the background after ready; shards that fail become read-only (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, failure isolation per line).
- Schema library: JsonSchema.Net. NJsonSchema remains an alternative that needs server GC (`par-sgc`).

### Consequences

- Ready time (comparison 6.2 and 5.5): T1 (a) `cs par` at s12m 7.67 (`jsys0`) to 24.51 s (`jsys1`), 0.13 to 0.41 of the limit; 8 workers are enough (`nxt-w8` 0.14 to 0.18).
- SQL availability, inferred: the index fill (M6 `sqlite-mem` `build`, single-threaded) takes about 49 to 74 s at s12m (48.55 s on `nxt-w8` to 74.45 s on `jsys0`), so SQL is available roughly that long after ready (for example 51 to 59 s on `nxt`); SQL ready after start at s12m is 59.44 to 88.09 s (T1 (b) as a sum of medians). The background fill next to a serving process was not measured as one sequence, and its effect on concurrent API reads was not measured either.
- Memory (comparison 5.5 and 7.4): the objects need about 340 to 470 bytes per entity, 0.3 to 0.5 GiB at s1m and 3.4 to 7.0 GiB at s12m; the index adds up to about 6.0 to 6.3 GiB at s12m (an upper bound); objects plus index at s12m need up to 11.88 (`jsys1`) to 13.03 GiB (`jsys0`), T2 (b) `cs par+sqlite-mem` 0.68 to 0.75 of the limit at width 3 (an upper bound). Plan the memory with the index switched on, or switch it off on small hosts.
- Writes: T3 (b) = M3 plus the M6w row update passes at width 3 on every host run except `jsys1` at s12m (2 of 3 cells, 0.66 to 1.26 of the limit, U1, as T3 (a)); the row update adds at most about 0.06 ms (C# RESULTS 6.7).
- Start-up with P-a (M1b `cs par jsonschema-net`, warm): at s12m 18.41 to 53.89 s, worst value / limit per host run 0.37 (`nxt`) to 0.90 (`jsys1`). P-c reaches ready as T1 (a) and validates afterwards.
- Weakest host run: `jsys1` (virtual machine with a slow cold page cache; comparison 7.7). The full rebuild passes there (0.41 of the limit at s12m), P-a is thin (0.90, and measured warm while cold loads are slower on this VM), M6c fails cold, and T3 fails at s12m width 3 (U1).
- A persisted cache is not used; "rebuild everything, persist nothing" stays the invariant (carried forward below).
- API multi-hop queries run on the objects, SQL serves ad-hoc queries: REQ 4d76e656 (multi-hop query via a derived SQLite index) is superseded by REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (Multi-Hop Traversal on the In-Memory Graph) and REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (Optional Read-Only SQL Query Index); REQ 06f32855 (Full Rebuild of Derived State on Process Start) is rewritten (FEAT feat-4-spike-cmp, Phase 135, 2026-12-21).
- Writes and reads of the objects: the write concurrency is decided in DEC ad34e8d1-ba76-4176-affc-31f843d94961, which replaces the type-level write lock carried forward below: one in-process lock serializes all API writes and shard reloads, and reads take no lock. Readers never see a half-done write because the writer uses copy-on-write: it builds a new entity object and replaces the reference; entities are immutable after construction (init-only properties in `Biz.Dfch.GraphMgr.Model.V1`), and readers get entities through the getter-only interfaces `IEntity`, `INode` and `IEdge` (owner decision of 2027-01-01; QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0080).
- Cold start (RSK outcome of 2026-12-22): RSK 8401d706-a3dd-4205-9675-f73daec6d144 now covers only the full rebuild of the object graph and is closed (within the T1 limit on all five host runs); the cold-start cost of re-embedding is RSK 37596920-945b-46e1-a92b-6dad019d6c15 (open).
- This DEC and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f together supersede DEC 4a3b078a as of 2026-12-21 (FEAT feat-4-spike-cmp REQ-005, Task 130.110); DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f replaces its "one git commit per API write" part.

### Confirmation

Owner acceptance of this DEC (FEAT feat-4-spike-cmp, Task 130.105). Not measured and to be measured at implementation (comparison 6.2 and 8): the background fill of the index next to a serving process, the authorizer and progress handler, and the cost of keeping the index rows in step on reload.

## Roles and Responsibilities

### Accountable

The project owner, who decided this question on 2026-12-20 after the review of the perf spike comparison.

### Responsible

- The GraphMgr development team (the follow-up feature that updates the specification documents, and the implementation).

### Consulted

- The perf spike features FEAT feat-1-spike-cs, FEAT feat-2-spike-py, FEAT feat-3-spike-base and FEAT feat-5-spike-dgx2, through their results.

### Informed

- All future maintainers of the GraphMgr specification documents.

## Tags

- in-memory-model
- cold-start
- sqlite
- validation
- perf-spike

## Source

Owner decisions of 2026-12-20 on questions D2 and D5 of the perf spike comparison (FEAT feat-4-spike-cmp, Task 120.120; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d sections 6.2 and 6.5 "Owner decision").

## Related Artifacts

### Requirements

- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f: Multi-Hop Query via Derived SQLite Index

  Superseded by REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa and REQ 74be7451-2b4a-4173-827f-098ccf795fe4 as of 2026-12-21.

- REQ 06f32855-c050-4fcd-8538-a3550ccff070: Full Rebuild of Derived State on Process Start
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock

### Decisions

- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: Derived State and Query Layer: Full Rebuild on Startup, SQLite with sqlite-vec

  Superseded by this DEC together with DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f as of 2026-12-21 (Task 130.110).

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

  Supersedes DEC 4a3b078a together with this DEC.

### Goals

- GOL a72b270f-2caf-4654-bf72-9dfa750f26ea: Support Multi-Hop and Similarity Queries of the Graph

### Risks

- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild
- RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding

## Pros and Cons

### Option 1: (a) objects only

Pros: fastest queries and writes; passes T1 with a full rebuild; one representation. In C# all T1 to T5 cells pass at width 3 on every host run except T1 at s1m on `jsys1` (`cs st` cold) and T3 at s12m on `jsys1` (U1) (comparison 6.2). Cons: memory grows with the store; no SQL; embeddings need a separate store.

### Option 2: (b) hybrid, objects plus a SQLite index built before ready

Pros: SQL next to the objects from the start. Cons: T1 fails at s12m in almost every composite on every host run (C# 14 to 18 of 18 cells per host run; value / limit 0.99 to 2.59 over the composites; comparison 6.2), because the SQLite build is added to the load; double memory and write path; queries no faster than (a) (M5 is the faster part in every cell; C# RESULTS 6.8).

### Option 3: (c) SQLite only

Pros: the lowest memory in the file variant (`sqlite-file` 0.10 to 0.11 of the limit at s12m); SQL and sqlite-vec in one place; restart from a cache. Cons: C# `sqlite-mem` fails T5 at both sizes (worst value / limit per host run and size 1.58 to 3.08; at s12m 11 of 15 cells fail) and T4 at s12m ratio 10 on every host run (U3); T1 (c) `cs sqlite-mem` fails at s12m in most cells; the `:memory:` variant (0.38 to 0.40 of the T2 limit at s12m) needs no less memory than the objects (`cs st` 0.30 to 0.32, `cs par` 0.33 to 0.37 at width 3); the full rebuild with `sqlite-file` fails T1 at s12m on every host run (comparison 6.2, 6.5).

### Option 4: option B, objects plus an optional read-only SQLite `:memory:` index filled after ready (chosen)

Pros: ready time, T4 and T5 as (a); SQL available for ad-hoc queries and as a home for sqlite-vec; switchable for small hosts; one write path. Cons: SQL is available only about 49 to 74 s after ready at s12m (inferred); objects plus index need up to 11.88 to 13.03 GiB at s12m; the index rows must be kept in step on every write and reload; the background fill, the authorizer and the progress handler were not measured.

### Option 5: SQL as the write path with triggers that write the shards

Rejected: file I/O inside transactions; a rollback leaves shard files and database inconsistent; a shard rewrite per row; it bypasses the validation and referential-integrity checks of the core library and the single-write-path rule (AGENTS.md "Planned architecture").

### Option 6: full rebuild on every start, no cache (chosen for D5)

Pros: one invariant, nothing persisted; with the parallel loader it passes T1 in model (a) on every host run (`cs par` at most 0.41 of the limit); it beats the objects-from-cache option in every cell (M6c-o 1.45 to 6.07 times slower than `cs par`; at s12m 1.50 to 6.03). Cons: start-up time grows with the store (about linear in the entity count or a little faster, comparison 5.1); it fails T1 at s12m for the SQLite models (not chosen).

### Option 7: incremental cache (M6c for SQLite models, M6c-o for objects)

Pros: fast start at s12m for the SQLite models (M6c). Cons: a second persisted state to keep consistent; for objects it is slower than the full rebuild (above); M6c fails cold on `jsys1` (s1m 3 of 6 cells up to 3.13, s12m 6 of 6 up to 5.59 of the limit); warm M6c and M6c-o values are suspect (U4, issue #11).

### Option 8: validation policy P-a (default) and P-c, with JsonSchema.Net (chosen)

Pros: P-a validates everything before ready and stays within the T1 limit on every host run (M1b `cs par jsonschema-net` at s12m 0.37 to 0.90); P-c keeps the ready time of (a) where P-a is thin (`jsys1`). JsonSchema.Net passes without server GC. Cons: two policies to implement and test; P-c serves entities before they are validated (shards that fail become read-only). NJsonSchema (`cs par njsonschema`) fails at s12m on `jsys0`, `jsys1` and `dgx2` without server GC; `cs par-sgc njsonschema` passes everywhere (0.36 to 0.61; comparison 3.1, 6.5).

## More Information

### Carried forward from DEC 4a3b078a

The following parts of DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 were not decided again by the spike and stay valid (FEAT feat-4-spike-cmp REQ-004, REQ-005 and Design Notes "Expected DECs", as amended on 2026-12-20). Quotes are verbatim; the note after each states its status under this DEC.

- SQLite rather than DuckDB. DEC 4a3b078a, `### Confirmation`: "The user chose SQLite over DuckDB, confirmed the rebuild-from-scratch policy for the manifest, and extended it to the SQLite index and the vector-embedding index (rejecting a persistent embedding cache) during the 2026-10-10/11 design discussion (first-conversation.md sections 3.3, 3.4, 5.7, and 6)." DEC 4a3b078a, `## Decision Outcome`: "SQLite is the query engine: tables nodes(id, type, created, updated, attrs JSON) and links(id, type, src, dst, directed, created, updated, attrs JSON), with WITH RECURSIVE for multi-hop traversal; harder graph algorithms (weighted shortest path, centrality) can later layer networkx over a materialized subgraph pulled via SQL." Status: relevant, because the optional query index is SQLite. Changed: the API multi-hop queries run on the objects, not through `WITH RECURSIVE`; the table layout of the index is decided at implementation (the spike used its own shared SQL definitions, `spike/perf/sql/`).
- sqlite-vec for embeddings. DEC 4a3b078a, `## Decision Outcome`: "Embeddings of each entity's name + description are computed by a small local model and stored via the sqlite-vec extension in the same database; a dedicated ANN library is the fallback if sqlite-vec proves insufficient." Status: relevant (no longer an open question by premise, because a SQLite index exists).
- Type-level write locks. DEC 4a3b078a, `## Decision Outcome`: "Concurrency uses an in-process write lock at type-level granularity as the starting point (one-file-per-edge supports finer per-id locking later)." Status: replaced by DEC ad34e8d1-ba76-4176-affc-31f843d94961 (single writer): a shard holds entities of many types (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), so type-level locks would allow lost updates; per-shard locks are the upgrade path.
- One shared core library with thin REST and MCP layers. DEC 4a3b078a, `## Decision Outcome`: "All behavior lives in one shared core library (the ABI); REST and MCP are thin, logic-free transport wrappers; every API-driven write produces exactly one git commit." Status: the first two clauses stay valid; the last clause ("every API-driven write produces exactly one git commit") is replaced by DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (commits at stable states, made by the user).
- Rebuild everything, persist nothing. DEC 4a3b078a, `## Decision Outcome`: "No derived state persists across restarts: the manifest, the SQLite index, and the embeddings are all rebuilt from scratch on every process start, accepting a slower cold start as the corpus grows." DEC 4a3b078a, `### Consequences`: "The "rebuild everything, persist nothing" rule keeps one consistency invariant and makes any suspected index simply nukable." Status: still valid; confirmed for the objects and the index by the D5 decision (full rebuild, no cache). The index is now filled after ready instead of before.
- networkx layering for hard graph algorithms (quoted in the first item: "harder graph algorithms (weighted shortest path, centrality) can later layer networkx over a materialized subgraph pulled via SQL"). Status: the premise (a Python implementation) no longer holds after DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (C#); recorded as an open question below.

### Open questions

- Hard graph algorithms: a .NET graph library or own code instead of networkx (D1 = C#).
- Search and embeddings: the search design is open ([issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26)). Owner decisions of 2026-12-23 recorded there: the Python sidecar is rejected; lexical search is the standard search; static embeddings are accepted for similarity search; GPU support and transformer models are deferred. Embedding rebuild time on every start was not measured (comparison 8); DEC 4a3b078a already named re-embedding as "the first genuinely slow part at scale" (RSK 37596920-945b-46e1-a92b-6dad019d6c15).
- Where embeddings live when the switchable index is switched off: not decided by the owner; noted here for the embedding design (sqlite-vec presumes the SQLite index).
- Per-shard locks as the upgrade path of the single writer: needs a rule for writes that touch more than one shard (DEC ad34e8d1-ba76-4176-affc-31f843d94961).

### Unexplained findings and not covered

- U1 (comparison 6.0): the M3 write p99 tail; on `jsys1` at s12m width 3 T3 (a) and (b) fail in 2 of 3 cells. It affects (a) and (b) alike.
- U2, U3: the M6 neighbours p99 tails count against model (c) only and do not change the decision; (c) fails T5 on every host run even without them.
- U4: warm M6c and M6c-o values are suspect (issue #11); no verdict depends on them, and the decision does not use a cache.
- Not covered (comparison 6.2, 6.5 and 8): the background fill as one sequence next to a serving process; the authorizer and progress handler; the cost of keeping index rows in step on reload (M6w measured the row update of a single write only); a binary object snapshot as a cache; embeddings; mixed concurrent read and write load; the background load of the host runs.

### Evidence by host run (C#, width 3; comparison 6.2, 6.5, 5.5)

| Host run | Size | Ready = T1 (a) `cs par` (s) | Index fill (s) | T2 (b) `cs par+sqlite-mem` (upper bound) | T3 (b) `cs st+sqlite-mem` | M6c-o / `cs par` | P-a: M1b `cs par jsonschema-net` (s; value / limit) |
|---|---|---:|---:|---:|---:|---:|---:|
| nxt | s1m | 0.779 to 2.01 | 3.80 to 4.46 | 0.43 to 0.44 | 0.01 to 0.02 | 1.71 to 4.06 | 2.20 to 2.46 (0.22 to 0.25) |
| nxt | s12m | 9.06 to 17.05 | 50.78 to 59.41 | 0.69 to 0.71 | 0.05 to 0.07 | 2.17 to 4.62 | 18.41 to 21.91 (0.31 to 0.37) |
| nxt-w8 | s1m | 0.933 to 1.00 | 3.67 to 4.02 | 0.42 to 0.44 | 0.01 to 0.02 | 3.32 to 4.26 | 2.53 to 2.66 (0.25 to 0.27) |
| nxt-w8 | s12m | 8.16 to 10.89 | 48.55 to 53.33 | 0.71 to 0.75 | 0.06 | 3.61 to 4.70 | 19.87 to 23.26 (0.33 to 0.39) |
| jsys0 | s1m | 0.662 to 0.742 | 4.84 to 5.25 | 0.45 to 0.47 | 0.02 to 0.03 | 5.13 to 6.07 | 3.26 to 3.48 (0.33 to 0.35) |
| jsys0 | s12m | 7.67 to 9.23 | 68.62 to 74.45 | 0.71 to 0.75 | 0.08 to 0.09 | 4.39 to 6.03 | 36.78 to 41.10 (0.61 to 0.68) |
| jsys1 | s1m | 1.95 to 1.99 | 4.30 to 4.81 | 0.43 to 0.45 | 0.01 | 1.45 to 1.97 | 4.64 to 4.91 (0.46 to 0.49) |
| jsys1 | s12m | 21.47 to 24.51 | 62.29 to 66.62 | 0.68 to 0.71 | 0.66 to 1.26 (2 of 3 fail) | 1.50 to 1.69 | 48.34 to 53.89 (0.81 to 0.90) |
| dgx2 | s1m | 0.750 to 0.914 | 3.72 to 4.03 | 0.42 to 0.43 | 0.01 | 3.48 to 4.68 | 2.78 to 2.86 (0.28 to 0.29) |
| dgx2 | s12m | 7.89 to 10.92 | 52.76 to 57.82 | 0.68 to 0.70 | 0.01 to 0.03 | 3.56 to 5.13 | 25.09 to 28.78 (0.42 to 0.48) |

### References

- TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d: Perf Spike: Comparison (the evidence, options, owner decisions, register of unexplained findings, caveats and "not covered" items).
- TXT b24ac8ee-ed13-4d39-b455-eb4880ed8e4f: Perf Spike: Results (shared, M7 and base).
- TXT ee74c211-60b0-43e3-9640-cb034b488cb3: Perf Spike: Results (C# / .NET 10).
- TXT 42b34b6b-fe39-4af9-949c-579faeb3f234: Perf Spike: Results (Python 3.14).
- FEAT feat-4-spike-cmp: Perf Spike: Comparison and Decisions (owner decisions in Decisions Made of 2026-12-20 16:50; REQ-004 and REQ-005).
- Git tag `spike-perf-results` (annotated, on commit 83f1e28b55c0b095509244552eea43508500c91a): all result records and the four TXTs. `spike/perf/README.md` and the other `spike/perf` paths cited above resolve only at this tag; `spike/` is not on `dev`. Raw data outside git: orphan branch `archive/spike-perf-raw`, commit c17cc304.
- Issues: [#1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1) (C# spike), [#2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2) (Python spike), [#3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3) (spike base), [#4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4) (comparison and decisions).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2027-01-01 08:54:18.885+01:00 - Text rewritten to state the decision in force (GitHub issue #51)

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Worked into the text above: the type-level write lock corrected by DEC ad34e8d1-ba76-4176-affc-31f843d94961 (entry of 2026-12-21 15:55; Consequences, Carried forward, Open questions); the REQs rewritten or superseded (entry of 2026-12-22); the current titles of REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 and RSK 8401d706-a3dd-4205-9675-f73daec6d144 (entry of 2026-12-23 11:03); the RSK outcome, the spike paths and the search-design decisions (entry of 2026-12-23 13:25). Also stated: the owner decision of 2027-01-01 on copy-on-write and immutable entities (DEC ad34e8d1-ba76-4176-affc-31f843d94961, QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0080), and "files" for the former "attachments". Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision of this DEC (objects in memory, an optional read-only SQLite index, full rebuild on every start, validation policy) is unchanged.

### 2026-12-23 13:25:28.516+01:00 - RSK outcome, spike paths and search design (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items W2 and O1).

- RSK outcome of 2026-12-22 (FEAT feat-4-spike-cmp, Task 135.130): RSK 8401d706-a3dd-4205-9675-f73daec6d144 was split; it now covers only the full rebuild of the object graph and is closed (within the T1 limit on all five host runs). The cold-start cost of re-embedding is RSK 37596920-945b-46e1-a92b-6dad019d6c15 (open).
- `spike/perf/README.md` and other `spike/perf` paths cited above resolve only at the tag `spike-perf-results`; `spike/` is no longer on `dev`.
- Embeddings (`## More Information`, open questions): the search design is tracked in [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26). Owner decisions of 2026-12-23 recorded there: the Python sidecar is rejected; lexical search is the standard search; static embeddings are accepted for similarity search; GPU support and transformer models are deferred.

### 2026-12-23 11:03:03.773+01:00 - Current titles of linked documents (FEAT feat-22-spec-followup)

Linked documents were retitled after acceptance (FEAT feat-4-spike-cmp, Phase 135). The link lines above are as of acceptance and are not changed; the current titles are (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items L2 and L3):

- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- RSK 8401d706-a3dd-4205-9675-f73daec6d144: Cold-Start Degradation from Full Rebuild (the re-embedding part is now RSK 37596920-945b-46e1-a92b-6dad019d6c15: Cold-Start Cost of Re-Embedding)

### 2026-12-22 18:34:54.000+01:00 - Listed REQs rewritten or superseded (FEAT feat-4-spike-cmp Phase 135)

The REQs listed under `### Requirements` and named in `### Consequences` as needing rewriting in the follow-up feature were rewritten or superseded in FEAT feat-4-spike-cmp, Phase 135, on 2026-12-21 (Tasks 135.100 and 135.110; see each REQ's `## Notes`). The titles and the wording above are as of acceptance and are not changed.

- REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f: superseded by REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (Multi-Hop Traversal on the In-Memory Graph) and REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (Optional Read-Only SQL Query Index).
- REQ 06f32855-c050-4fcd-8538-a3550ccff070: rewritten (Full Rebuild of Derived State on Process Start).
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: rewritten, now "Single Writer Lock" (DEC ad34e8d1-ba76-4176-affc-31f843d94961, accepted by the owner on 2026-12-22).

### 2026-12-21 15:55:22.000+01:00 - Carried-forward type-level write lock corrected by DEC ad34e8d1

- The carried-forward "type-level write locks" (`## More Information`, "Carried forward from DEC 4a3b078a") and the open question on a finer write-lock granularity are corrected by DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer (draft, from the REQ walkthrough with the owner on 2026-12-21; FEAT feat-4-spike-cmp, Tasks 135.100 and 135.110): a shard holds entities of many types (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), so type-level locks allow lost updates; GraphMgr uses a single in-process write lock for all writes, and per-shard locks are the upgrade path.
- The rest of this decision still holds.

### 2026-12-21 09:47:00.000+01:00 - Accepted; supersedes DEC 4a3b078a together with DEC 9bfe464d

Accepted by the owner on 2026-12-21 (FEAT feat-4-spike-cmp, Task 130.105); supersedes DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: Derived State and Query Layer: Full Rebuild on Startup, SQLite with sqlite-vec, together with DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (Task 130.110).

### 2026-12-20 22:10:48.000+01:00 - Created

Drafted from the owner decisions of 2026-12-20 on questions D2 and D5 (FEAT feat-4-spike-cmp, Task 130.100); awaiting owner acceptance (Task 130.105). Will supersede DEC 4a3b078a together with DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f after acceptance.
