---
classification: null
created: '2026-10-13T04:23:48.253+02:00'
id: 7f0637c2-9989-4d06-b1de-7c8a402aa17b
status: draft
type: uc
updated: '2026-12-31T16:05:45.125+01:00'
version: 2.1.0
---

# Query the Graph with a Multi-Hop Traversal

## Characteristic Information

### Goal in Context

As a user or downstream system, I want to traverse the graph beyond direct neighbours (for example, all nodes reachable within N hops from a start node, optionally filtered by type), so that I can answer dependency-closure and reachability questions.

### Scope

GraphMgr query path (in the core library: the traversal over the in-memory graph, the optional read-only SQL query index for ad-hoc queries, and the query surface through the core library, the REST API or the MCP server).

### Level

User Goal

### Preconditions

- GraphMgr has reported ready: the in-memory graph has been rebuilt from the shard files.

### Success End Condition

- The query returns the correct reachable set with hop counts and paths, computed from the in-memory graph; each node appears at most once, even when the graph contains cycles.

### Failed End Condition

- If GraphMgr has not reported ready (the in-memory graph is still being rebuilt at start), the query surface reports the system as not ready rather than returning partial results silently.

### Primary Actor

User (or a downstream system; through the core library, which is the .NET API, or through the REST API or the MCP server).

### Secondary Actors

- Optional SQL query index (read-only; ad-hoc queries only)

### Trigger

The user submits a traversal query with a start node, a maximum depth, the edge types and directions to follow, and optional node and edge type filters.

### Frequency

Regular; the primary read workload alongside simple lookups.

### Performance Target

Traversal results come from the in-memory graph, not from a re-scan of the shard files or from the SQL index. The latency thresholds of the neighbour and 2-hop queries are verified by VCR a6559738-29ce-428e-b667-68cafcfb70c2 for REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa.

## Main Success Scenario

1. The user submits a multi-hop traversal query (start node, maximum depth, edge types and directions, optional type filters).
2. GraphMgr traverses the in-memory graph from the start node up to the maximum depth, visiting each node at most once and not following dangling edges (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
3. GraphMgr returns the reachable nodes with hop counts and the traversed paths.
4. The user uses the result set, optionally filtered further by type-specific attributes.

## Extensions

### Extension 2a. A write or a shard reload happens while the query runs

1. The query takes no lock and sees the graph as it was either before or after each complete write or shard reload, never a partial one (for writes DEC ad34e8d1-ba76-4176-affc-31f843d94961 and REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2; for shard reloads REQ 6d237d5a as extended on 2026-12-24, which settles the owner decision of 2026-12-23, FEAT feat-22-spec-followup Task 120.150). A node-shard reload includes the re-evaluation of the dangling state of the edges of its changed nodes (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6), and the query sees that whole reload or nothing. The single write lock only keeps writes and other reloads out; how reads see a complete reload without taking the lock is decided at implementation (DEC ad34e8d1-ba76-4176-affc-31f843d94961).
2. A subsequent query reflects the change; an out-of-band change is visible at the latest within the throttle interval plus the time the reload waits for the single write lock plus the time to reload the shard (REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7).

### Extension 4a. The user needs an ad-hoc query that the traversal API does not offer

1. The user submits a read-only SQL query over the `nodes` and `edges` tables to GraphMgr.
2. GraphMgr runs the query on the optional SQL query index; it rejects any statement that would modify data and stops a query that exceeds the run-time limit. Dangling edges keep their rows with the column `dangling` set, so a query that should match the traversal filters on it (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6).
3. GraphMgr returns the result rows to the user.

### Extension 4b. At Extension 4a step 2, the SQL query index is disabled or not yet filled

1. GraphMgr reports the SQL query index as not enabled, or as not ready while it is being filled after start, instead of returning an empty result.
2. The user retries after the fill, or uses the traversal of the main scenario.

### Extension 4c. The result set is needed for a harder graph algorithm

1. GraphMgr runs the algorithm (for example weighted shortest path or centrality) on the in-memory graph, or on a subgraph of it, with a .NET graph library or its own code (choice open).
2. Return the algorithm result to the user.

## Open Issues

- The library for harder graph algorithms (a .NET graph library or own code) is not yet chosen.
- The query operations offered over REST and MCP are open in issue #27.

## Related Information

### Notes

- REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph
- REQ 74be7451-2b4a-4173-827f-098ccf795fe4: Optional Read-Only SQL Query Index
- REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7: Detection of Out-of-Band Changes Including Uncommitted Edits
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- Rewritten on 2026-12-23 (FEAT feat-22-spec-followup, TSK 066a53fa-5f53-4b60-9476-a990cf646b0d items U12 and U13): traversal on the in-memory graph instead of recursive CTEs over the SQLite index; SQL only as the optional ad-hoc path; networkx replaced by a .NET graph library or own code (open); the read-consistency open issue stated as decided (owner decision of 2026-12-23; DEC ad34e8d1, REQ 0acf8b18); "data directory" instead of "git working tree"; the SQL column note moved to the optional index; links to the superseded REQ 4d76e656 and DEC 4a3b078a replaced.
- Revised on 2026-12-23 after the feature review (FEAT feat-22-spec-followup, Phase 165): actor names harmonised; Extension 4a runs the SQL query through GraphMgr; new Extension 4b for a disabled or not yet filled SQL index (REQ 74be7451); the harder-algorithm extension is now 4c; Extension 2a cites the owner decision for shard reloads.
- Revised on 2026-12-24 after the follow-up review (FEAT feat-22-spec-followup, Task 168.160): Extension 4b names its condition "at Extension 4a step 2" (the specmgr UC format does not accept nested numbers such as 4a2a); Extension 2a includes the cross-shard re-validation in the reload (REQ e3883e45).
- Revised on 2026-12-24, option B (FEAT feat-22-spec-followup, Task 169.160): traversals do not follow dangling edges (step 2); Extension 2a re-evaluates the dangling status and no longer gives the write lock as the reason why readers see a whole reload (third review D1).
- Revised on 2026-12-25 (FEAT feat-22-spec-followup, Task 161.150; fourth review I4, G4): Extension 2a cites REQ 6d237d5a for reloads and includes the lock wait in the visibility bound; Extension 4a notes that SQL queries filter on `dangling`.
- Revised on 2026-12-31 (FEAT feat-48-node-edge-spec (Task 140.100)): wording only: "dangling status" becomes "dangling state", "the status column `dangling`" becomes "the column `dangling`"; derived states are named, never called "status" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0090 (v)).

### Assumptions

- The shard files in the data directory are the sole source of truth; the in-memory graph and the SQL index are derived and rebuilt on every start.
- In the optional SQL index, the core attributes are SQL columns and the type-specific attributes are in a JSON column (REQ 74be7451).
