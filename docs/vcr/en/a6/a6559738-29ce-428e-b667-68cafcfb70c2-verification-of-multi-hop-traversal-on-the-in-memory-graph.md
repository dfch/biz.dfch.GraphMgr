---
classification: null
created: '2026-12-22T18:50:18.490+01:00'
id: a6559738-29ce-428e-b667-68cafcfb70c2
status: draft
type: vcr
updated: '2026-12-31T16:05:51.077+01:00'
version: 1.1.0
---

# Verification of Multi-Hop Traversal on the In-Memory Graph

## Verifies

REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa: Multi-Hop Traversal on the In-Memory Graph

This record defines how multi-hop traversal is verified: queries over the in-memory graph follow edges by type and direction from a start node up to a caller-given maximum depth, optionally filtered by node and edge type, and return each node at most once, also when the graph contains cycles. It also verifies the 1-hop and 2-hop query times against the spike thresholds T4 and T5.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): A known chain is traversed up to the maximum depth

On the chain A→B→C→D, a traversal from A along outgoing edges returns B, C and D with depths 1, 2 and 3 at maximum depth 3, and only B and C at maximum depth 2.

#### Test Steps

1. Create nodes A, B, C, D and directed edges A→B, B→C, C→D through the core library.
2. Traverse from A, outgoing, maximum depth 3; assert the result {B:1, C:2, D:3}.
3. Traverse from A, outgoing, maximum depth 2; assert the result {B:1, C:2}.

### AC-002 (Test): Direction and type filters are applied

The traversal follows only edges in the requested direction (outgoing, incoming, or both) and of the requested edge types, and returns only nodes of the requested node types.

#### Test Steps

1. Create a graph with two edge types E1 and E2, two node types P and Q, and edges in both directions around a start node S.
2. Traverse from S with direction outgoing, incoming and both; assert each result against the expected set.
3. Traverse with an edge type filter E1, and with a node type filter P; assert each result against the expected set.

### AC-003 (Test): Each node appears at most once, also with cycles

On a graph with a cycle A→B→C→A, a self-loop and a diamond (two paths to the same node), the traversal terminates, returns each reachable node exactly once, and reports its smallest depth.

#### Test Steps

1. Create the cycle, a self-loop on B, and a diamond B→D, C→D.
2. Traverse from A, both directions, maximum depth 10.
3. Assert that the call returns, that no node id occurs twice, and that each depth is the shortest path length.

### AC-004 (Test): Results equal a reference breadth-first search on a random graph

On a random graph of 1 000 nodes with known planted paths, the traversal result for every start node equals the result of an independent reference breadth-first search: no false positives, no false negatives.

#### Test Steps

1. Generate a random graph with 1 000 nodes and planted multi-hop paths; load it.
2. For each planted start node and maximum depths 1 to 4, compare the traversal result with the reference search.
3. Assert zero differences.

### AC-005 (Test): Traversal runs on the in-memory graph without the SQL query index

With the SQL query index disabled, every traversal of AC-001 to AC-004 returns the same results.

#### Test Steps

1. Disable the SQL query index and restart GraphMgr.
2. Repeat AC-001 to AC-004; assert identical results.

### AC-006 (Test): A neighbour query (1 hop) meets T4

The p99 of the neighbour query (distance 1, all edge types, both directions) is at most 1 ms on the reference data set s1m and at most 5 ms on the reference data set s12m (synthetic, `spike/perf` at tag `spike-perf-results`), at shard width 3, on each of the five reference host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`). Threshold T4 of `spike/perf/README.md` section 14.

#### Test Steps

1. Run the M5 `neighbours` series of `spike/perf` (start list `start/neighbours.txt`, one untimed and one timed pass) with the C# implementation on `s1m-r{3,5,10}-c3` and `s12m-r{3,5,10}-c3`.
2. Assert that the visited counts equal `expected/visited.jsonl`.
3. Assert that the median p99 of each cell is at most 1 ms (s1m) or 5 ms (s12m), and report the margin.

### AC-007 (Test): A 2-hop query meets T5

The p99 of the 2-hop query (distance 1 to 2 over the edge types of the `spike/perf` `hop2` query, ignoring direction) is at most 50 ms on the reference data set s1m and at most 500 ms on the reference data set s12m (synthetic, `spike/perf`), at shard width 3, on each of the five reference host runs. Threshold T5 of `spike/perf/README.md` section 14.

#### Test Steps

1. Run the M5 `hop2` series of `spike/perf` (start list `start/hop2.txt`) with the C# implementation on the same datasets as AC-006.
2. Assert that the visited counts equal `expected/visited.jsonl`.
3. Assert that the median p99 of each cell is at most 50 ms (s1m) or 500 ms (s12m), and report the margin.

### AC-008 (Test): Undirected edges and entity filters in traversals

#### Test Steps

1. Create nodes A, B and C, a directed edge A→B and an edge of an undirected type between C and B (stored with src C, dst B).
2. Traverse from A with direction outgoing and maximum depth 2; assert that B and C are returned, because the undirected edge is followed from B to C.
3. Give B the label `skip` and A and C the label `keep`; traverse from A with the node filter "labels all of `keep`"; assert that B is not walked through and C is not reached.

## More Information

Deciding DEC: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (API queries run on the in-memory objects; hard graph algorithms are an open question). Related REQs: REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (optional SQL query index for ad-hoc queries), REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (edges, directed unless their type is undirected). This record replaces the deleted verification record with id 33cbec49-263d-4dbf-981d-3a52836100e9 of the superseded REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f (deleted on 2026-12-22); its chain and planted-path criteria are carried over in AC-001 and AC-004.

Reference figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 6.2, C#, objects model (a), width 3): T4 worst value / limit 0.09 to 0.27 at s1m and 0.16 to 0.18 at s12m; T5 0.19 to 0.26 at s1m and 0.25 to 0.28 at s12m; no cell failed. 3-hop queries have no threshold.

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 16:05:26.457+01:00 - Reference text (FEAT feat-48-node-edge-spec (Task 140.120))

Wording only: the reference to REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 no longer names a `directed` attribute (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0100).

### 2026-12-31 14:50:51.764+01:00 - Undirected edges and entity filters (FEAT feat-48-node-edge-spec, Task 130.140)

Updated for the extended statement of REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0100, 4.0010): new AC-008 tests that an edge of an undirected type is followed from both ends and that an entity failing the traversal filter is not walked through. The directed edges of AC-001 to AC-007 stay as they are.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
