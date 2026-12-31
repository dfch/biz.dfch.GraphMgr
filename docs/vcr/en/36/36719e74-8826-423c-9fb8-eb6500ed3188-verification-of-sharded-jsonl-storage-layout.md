---
classification: null
created: '2026-12-22T18:50:18.097+01:00'
id: 36719e74-8826-423c-9fb8-eb6500ed3188
status: draft
type: vcr
updated: '2026-12-31T16:05:52.982+01:00'
version: 1.1.0
---

# Verification of Sharded JSONL Storage Layout

## Verifies

REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout

This record defines how the storage layout is verified: nodes in `nodes/<prefix>.jsonl` and edges in `edges/<prefix>.jsonl`, where the prefix is the first three characters of the entity's own lowercase id and never of `src` or `dst`; lines sorted by id in ordinal order; an API write rewrites only the shard that holds the written entity. It also verifies the byte-identical rewrite of an unchanged shard and the single-write time against the spike threshold T3.

## Coverage

full

## Acceptance Criteria

### AC-001 (Test): Nodes and edges are stored in the shard of their own id prefix

Each node is a line of `nodes/<id[0:3]>.jsonl` and each edge a line of `edges/<id[0:3]>.jsonl` under the data directory; for an edge the prefix is taken from the edge's own id, also when it differs from the prefixes of `src` and `dst`.

#### Test Steps

1. Create 200 nodes and 600 edges through the core library.
2. For every entity, assert that its line is in the shard named after the first three characters of its own id, under `nodes/` or `edges/`, and in no other file.
3. Select edges whose id prefix differs from the prefixes of both `src` and `dst`; assert that they are in the shard of their own prefix.

### AC-002 (Test): Lines within a shard are sorted by id in ordinal order

After creates and deletes in random id order, the lines of every shard are sorted by id in ordinal (byte) order.

#### Test Steps

1. Create 2 000 entities with ids in random order and delete 200 of them.
2. For every shard file, assert that the sequence of ids equals the same ids sorted in ordinal order (as with `LC_ALL=C sort`).

### AC-003 (Test): An API write rewrites only the shard that holds the written entity

A create, an update and a delete each change exactly one shard file; all other shard files keep their bytes and modification times.

#### Test Steps

1. Record the bytes and modification times of all shard files.
2. Create one node, update one edge, delete one edge without a cascade (each as a separate step), and after each step compare with the record.
3. Assert that each step changed exactly the shard of the written entity.

### AC-004 (Test): Rewriting an unchanged shard is byte-identical

A shard file written by GraphMgr, loaded and rewritten without a change of content, is byte-identical to before: UTF-8 without a byte order mark, LF line endings only, a final newline, ordinal order of the lines.

#### Test Steps

1. Create entities in shard S through the core library; record the bytes of S.
2. Restart GraphMgr, then update an entity of S and update it back to its earlier values with a fixed test clock that restores `updated`.
3. Assert that S is byte-identical to step 1, that it contains no CR byte and no byte order mark, and that its last byte is LF.

### AC-005 (Test): A single write meets T3

The p99 of a single write without fsync, the maximum over the kinds node and edge, is at most 20 ms on the reference data set s1m and at most 50 ms on the reference data set s12m (synthetic, `spike/perf` at tag `spike-perf-results`), at shard width 3, on each of the five reference host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`). Threshold T3 of `spike/perf/README.md` section 14; when the SQL query index is enabled, the row update is included (T3 model (b)).

#### Test Steps

1. Run the write series of `spike/perf` M3 (the write lists `writes/m3`) with the C# implementation on `s1m-r{3,5,10}-c3` and `s12m-r{3,5,10}-c3`, without fsync, with and without the SQL query index.
2. Take the median p99 over the runs of each cell and the maximum over the kinds.
3. Assert that each value is at most 20 ms (s1m) or 50 ms (s12m), and report the margin as limit minus value and as value / limit.

### AC-006 (Analysis): The number of shard files is bounded

With a prefix of three lowercase hexadecimal characters there are at most 16^3 = 4 096 shard files per kind and 8 192 in total; the analysis confirms that no other file name is produced.

## More Information

Deciding DEC: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (sharded JSONL, width 3, shard key = the entity's own id). Related: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5; REQ 2026f706-e8cd-42c7-be67-db7746c16374 (lowercase id), REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (deterministic line format; AC-004 checks its file-level part), REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Files by URI: their content is not in shards), REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a (reload before a write). This record replaces the verification scope of the superseded REQ 41498f3b-3061-43d1-b910-44cc5d859409 and REQ e40ca5ca-23be-4d13-b0dc-2012548312b5, which had no VCR.

Reference figures (TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, comparison 3.1 and 6.3): at width 3 the C# single write passed T3 on every host run except `jsys1` at s12m, where 2 of 3 cells failed with up to 1.26 of the limit (unexplained finding U1); all other cells were at most 0.09 of the limit. The C# edge write p50 at s12m was 0.627 to 1.20 ms. AC-005 is therefore expected to fail on `jsys1` at s12m until U1 is explained or the owner decides otherwise.

By owner decision of 2026-12-22, AC-005 keeps T3 for all five host runs, including `jsys1`; the expected failure on `jsys1` at s12m (2 of 3 cells, up to 1.26 of the limit, unexplained finding U1) is a known finding and is tracked as a new risk in the RSK walkthrough (FEAT feat-4-spike-cmp, Task 135.130).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 16:05:26.457+01:00 - Reference text (FEAT feat-48-node-edge-spec (Task 140.120))

Wording only: REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 is now "Files by URI" (QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 1.0080).

### 2026-12-22 19:04:14.992+01:00 - T3 kept for all host runs; `jsys1` failure is a known finding (FEAT feat-4-spike-cmp, Task 135.120 follow-up)

Owner decision of 2026-12-22: AC-005 keeps T3 for all five host runs. The expected failure on `jsys1` at s12m (2 of 3 cells, up to 1.26 of the limit, U1) is a known finding, to be tracked as a new RSK in Task 135.130. No criterion changed; a sentence was added to `## More Information`.

### 2026-12-22 18:46:47.679+01:00 - Created

Created for the new REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 from the REQ walkthrough of 2026-12-21 (FEAT feat-4-spike-cmp, Task 135.120).
