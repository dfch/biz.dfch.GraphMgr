---
classification: null
created: '2026-12-20T22:11:03.145+01:00'
id: 0256d6fe-e130-4d77-a48c-2201ef13b856
status: accepted
type: dec
updated: '2027-01-01T08:54:48.119+01:00'
version: 1.1.0
---

# Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

## Context and Problem Statement

DEC a6235507 chose one file per entity (nodes as folders with attachments, edges as single files), directory-sharded by the first two hex characters of the entity's own id, and deferred sharded JSONL as a future opt-in. The 2026-12-13 design discussion replaced this with sharded JSONL for nodes and edges (one entity per line), the graph held in memory, a rewrite of only the affected shard per write, and attachments in separate storage providers. The perf spike measured the open part of this layout: the shard width, 2 or 3 hex characters (question D3).

The GraphMgr storage redesign of the 2026-12-13 design discussion (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, files (then called attachments) in separate storage providers) left six questions (D1 to D6) open. The perf spike measured them: FEAT feat-3-spike-base ([issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3)) provided the shared base and the git benchmark M7, FEAT feat-1-spike-cs ([issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1)) the C# / .NET 10 measurements, FEAT feat-2-spike-py ([issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2)) the Python 3.14 measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2`. FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) compared all results in TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, and the owner decided each question on 2026-12-20 (FEAT feat-4-spike-cmp, Decisions Made of 2026-12-20 16:50). The result records and the four TXTs are tagged `spike-perf-results`.

There is no single target host run (owner decision of 2026-12-20). GraphMgr may run on all five measured host runs and on other systems; the five host runs are reference classes: `nxt` (24 logical CPUs, the owner's workstation), `nxt-w8` (`nxt` with 8 workers), `jsys0` (120 logical CPUs, shared with other users), `jsys1` (72 logical CPUs, virtual machine) and `dgx2` (aarch64, 20 cores of two kinds, dedicated). This decision holds on all five host runs; the figures below give the range over the host runs and, where relevant, the weakest host run with its reason. Systems unlike the five host runs are an extrapolation (comparison 5.5).

How to read the figures: sizes s1m and s12m hold 1 million and 12 million entities (synthetic data, node-to-edge ratios 1:3, 1:5 and 1:10); widths 2 and 3 are the shard widths in hex characters. T1 to T7 are the spike thresholds (`spike/perf/README.md` section 14; decision criteria, not gates): T1 cold start until queries work (10 s at s1m, 60 s at s12m), T2 memory after load (2 GiB, 16 GiB), T3 single write p99 without fsync (20 ms, 50 ms), T4 neighbour query p99 (1 ms, 5 ms), T5 2-hop query p99 (50 ms, 500 ms), T6 stat sweep over all shards before a read (2 ms), T7 `git status` and `git add -A` plus `git commit` after 100 changes (2 s / 10 s at s1m, 5 s / 30 s at s12m). "value / limit" above 1.00 is a fail. Every number is a median over the runs and is taken from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d ("comparison" below, with its section number); statements of a cause are labelled inferred or hypothesis, as in the comparison.

## Decision Drivers

- T3 single write p99 (a write rewrites one shard file, so shard size sets the write cost) and T6 stat sweep over all shards, judged on all five host runs at s1m and s12m.
- T7 git cost after 100 changes, and git cost per stable state (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f).
- File and inode count, length of `git status` scans and stat sweeps (RSK 380eb6dc), against shard size, diff size and merge-conflict surface per shard.
- Change detection: a stat sweep before every read is only within T6 at width 2, so the shard width and the change-detection option are decided together (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
- Git-trackable plain text (GOL 1585066f; DEC 2c4a32c5).

## Considered Options

Shard width 2 hex characters (256 shard files per kind, 512 in total) or 3 (4 096 per kind, 8 192 in total), within the sharded JSONL layout of the 2026-12-13 design discussion. The one-file-per-entity layout of DEC a6235507 was the starting point of the redesign and was not measured again. The pros and cons are below and in comparison 6.3.

## Decision Outcome

Nodes and edges are stored as sharded JSONL, one entity per line, with a shard width of 3 hex characters, on all five host runs, tied to the throttled stat sweep plus watcher of DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5; every entity is sharded by its own id, never by `src` or `dst` (carried forward from DEC a6235507), and the files of a node (formerly called attachments) are URIs into separate storage providers (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6). At width 2 the single write T3 (a) fails at s12m on every host run in Python and on four of five in C# (up to 29.86 of the limit), and the typical write is already 7 to 11 times slower than at width 3; the T6 fail at width 3 (a stat sweep before every read) is removed by DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, which does not sweep before every read.

- Layout (as measured, `spike/perf/README.md` section 4): `nodes/<prefix>.jsonl` and `edges/<prefix>.jsonl`, where `<prefix>` is the first 3 characters of the entity's id; lines within a shard are sorted by id in ordinal (byte) order; a write rewrites only the affected shard file. At most 4 096 shard files per kind, 8 192 in total.
- Storage providers for files (formerly attachments): context from the 2026-12-13 design discussion (two components, the node-edge manager and storage providers), not re-decided here and not measured. The node folders with sibling attachment files of DEC a6235507 are replaced.
- Range over the host runs (comparison 6.3): at width 3 T3 (a) `cs st` passes on every host run except `jsys1` at s12m (2 of 3 cells, up to 1.26 of the limit; U1), and at width 2 it fails at s12m on `nxt` (10.23), `nxt-w8` (7.15), `jsys0` (1.30) and `jsys1` (29.86) and passes on `dgx2` (0.33); Python `cpython-st` fails at s12m width 2 on all five (1.88 to 11.42). C# edge p50 at s12m: width 2 5.89 to 9.79 ms against width 3 0.627 to 1.20 ms (ratio 5; C# RESULTS 6.7).
- Weakest host run for writes: `jsys1` (virtual machine), where T3 misses at s12m at both widths (width 2 up to 29.86, width 3 up to 1.26; U1).

### Consequences

- 16 times more files than width 2: 8 192 shard files to stat or watch; one stat sweep at width 3 costs about 2.5 to 5.9 ms (comparison 5.5), which is why it runs throttled, not before every read (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). Inode counts were not measured; RSK 380eb6dc (inode exhaustion) is closed (owner outcome of 2026-12-22, FEAT feat-4-spike-cmp, Task 135.130), because at most 8 192 shard files replace one file per entity.
- Smaller shard files, smaller writes and diffs: the mean shard at s12m width 2 is about 6 507 KiB (C# RESULTS 6.7); at width 3 the same data is spread over 16 times more files (inferred: about a sixteenth of that size per shard).
- Git (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f): T7 after 100 changes passes at width 3 on every host run; at s1m, width 2 costs several times the width-3 values for 100 changes and still passes (at most 0.117 of the limit; comparison 3.3, 6.3).
- The decision does not rest on U1 alone at s12m, because the typical write is slow at width 2; at s1m the width-2 T3 fails and on `jsys1` the width-3 fails rest on U1.
- REQ 41498f3b (node folder layout with attachments) is superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (Sharded JSONL Storage Layout), its attachment part by REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Files by URI), as of 2026-12-21 (FEAT feat-4-spike-cmp, Phase 135); RSK 380eb6dc is closed. The driver "every node and edge its own file" of DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b is replaced by "one line per entity in sharded plain-text files".
- This DEC supersedes DEC a6235507 as of 2026-12-21 (FEAT feat-4-spike-cmp REQ-005, Task 130.110).

### Confirmation

Owner acceptance of this DEC (FEAT feat-4-spike-cmp, Task 130.105).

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

- storage
- sharding
- layout
- perf-spike

## Source

Owner decision of 2026-12-20 on question D3 of the perf spike comparison (FEAT feat-4-spike-cmp, Task 120.120; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d section 6.3 "Owner decision").

## Related Artifacts

### Requirements

- REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53: Sharded JSONL Storage Layout
- REQ 48bb3b36-18a3-44b9-808d-057d9da561e6: Files by URI
- REQ 41498f3b-3061-43d1-b910-44cc5d859409: Node Folder Layout with Attachments

  Superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 as of 2026-12-21.

### Decisions

- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: Storage Layout: One File per Entity, 256 Id-Prefix Shards

  Superseded by this DEC as of 2026-12-21 (Task 130.110).

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

  Tied to this DEC: width 3 holds together with the throttled stat sweep plus watcher.

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control
- GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75: Provide a Generic, Extensible Typed Node/Edge Graph Model

### Risks

- RSK 380eb6dc-eb38-4046-8884-14b4058d6410: Inode Exhaustion on Fixed-Inode-Count Filesystems

## Pros and Cons

### Option 1: shard width 2 (512 shard files)

Pros: T6 passes on every host run (stat sweep over 512 files; C# at most 0.16, Python at most 0.32 of the 2 ms limit); fewer files. Cons: T3 fails at s12m (writes of multi-MB shards; C# on four of five host runs, Python on all five; up to 29.86 of the limit); the typical write is 7 to 11 times slower than at width 3 at s12m in C#, and Python `cpython-st` edge p50 at s12m width 2 is 33.88 to 51.69 ms against the 50 ms limit (Python RESULTS 6.6); T3 (c) fails at s12m width 2 in both languages; `git status` and `add` cost several times the width-3 values for 100 changes at s1m (comparison 6.3).

### Option 2: shard width 3 (8 192 shard files, chosen)

Pros: T3 passes on every host run except `jsys1` at s12m (U1); smaller writes and diffs; T7 passes. Cons: T6 fails on every host run in both languages (C# 1.40 to 2.97, Python 3.23 to 6.97 of the 2 ms limit), so a stat sweep before every read is not possible (resolved by DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5); 8 192 files to stat or watch.

## More Information

### Carried forward from DEC a6235507

The following part of DEC a6235507-22fa-4aed-a45e-d9707c0f13bd was not decided again by the spike and stays valid (FEAT feat-4-spike-cmp REQ-004, Design Notes "Expected DECs"). Quotes are verbatim.

- Shard by the entity's own id, never by `src`/`dst`. DEC a6235507, `## Decision Outcome`: "Both are directory-sharded by the first two hex characters of the entity's own id (256 shards per type); edges are sharded by their own id, never by src or dst." DEC a6235507, `### Consequences`: "O(1) update/delete and full per-entity write parallelism; a single node's burst of edges spreads evenly across shards because the shard key is the edge's own random id." Status: the shard key (the entity's own random id, never `src` or `dst`) and its reason (a node's burst of edges spreads evenly over the shards) stay valid; the width ("first two hex characters", 256 shards per type), the directory sharding, one file per entity and O(1) update per file are replaced by this DEC (3 characters, one JSONL shard file per prefix, a shard rewrite per write).

Not carried forward, because this DEC or the 2026-12-13 design discussion replaces them: one file per entity, node folders with sibling attachments, and the deferral of sharded JSONL. DEC a6235507 left the serialization format open ("The serialization format itself is deliberately left open (YAML was only a working placeholder)."); it is JSONL, one entity per line, as measured.

### Open questions

- The storage-provider model for files (formerly attachments): agreed in the 2026-12-13 design discussion and recorded here as context; its design is open and was not measured (comparison 8).
- Inode and file-count limits at 8 192 shard files: not measured; RSK 380eb6dc is closed, because the sharded layout has at most 8 192 shard files (owner outcome of 2026-12-22).

### Unexplained findings and not covered

- U1 (comparison 6.0): the M3 write p99 tail without fsync at width 2 in both languages, also some cells at width 3 on `jsys1`. It decides the width-2 T3 fails at s1m and the width-3 fails on `jsys1`; at s12m the decision does not rest on U1 alone. Hypotheses (not asserted): dirty-page writeback throttling without fsync, GC pauses or allocator and page-fault behaviour while serializing multi-MB shards; possible diagnostic follow-up (named, not decided): an M3 rerun with the fsync series first and dirty-page counters recorded.
- Not covered (comparison 6.3 and 8): git cost at width 2 for s12m (M7 ran s12m at width 3 only); the stat sweep (T6) splits by width in both languages, hence the tie to DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5; inode counts; storage providers and attachments; real data (synthetic data, comparison 7.7); the background load of the host runs.

### Evidence by host run (comparison 6.3; worst value / limit over the ratios, failed / judged cells)

| Host run | Size | T3 (a) `cs st` w2 | T3 (a) `cs st` w3 | T3 (a) `py cpython-st` w2 | T3 (a) `py cpython-st` w3 | T6 `cs st` w2 | T6 `cs st` w3 |
|---|---|---:|---:|---:|---:|---:|---:|
| nxt | s1m | 0/3 (0.22) | 0/3 (0.02) | 2/3 (3.25) | 0/3 (0.01) | 0/3 (0.16) | 3/3 (1.70) |
| nxt | s12m | 3/3 (10.23) | 0/3 (0.07) | 3/3 (4.35) | 0/3 (0.06) | 0/3 (0.11) | 3/3 (1.81) |
| nxt-w8 | s1m | 0/3 (0.28) | 0/3 (0.02) | 1/3 (1.27) | 0/3 (0.01) | 0/3 (0.11) | 3/3 (1.43) |
| nxt-w8 | s12m | 3/3 (7.15) | 0/3 (0.06) | 3/3 (4.16) | 0/3 (0.02) | 0/3 (0.11) | 3/3 (1.40) |
| jsys0 | s1m | 0/3 (0.32) | 0/3 (0.03) | 0/3 (0.14) | 0/3 (0.01) | 0/3 (0.14) | 3/3 (2.58) |
| jsys0 | s12m | 2/3 (1.30) | 0/3 (0.09) | 3/3 (3.86) | 0/3 (0.04) | 0/3 (0.13) | 3/3 (2.97) |
| jsys1 | s1m | 3/3 (3.76) | 0/3 (0.01) | 3/3 (4.20) | 0/3 (0.02) | 0/3 (0.09) | 3/3 (1.60) |
| jsys1 | s12m | 3/3 (29.86) | 2/3 (1.26) | 3/3 (11.42) | 1/3 (1.54) | 0/3 (0.10) | 3/3 (1.78) |
| dgx2 | s1m | 0/3 (0.07) | 0/3 (0.01) | 0/3 (0.07) | 0/3 (0.01) | 0/3 (0.12) | 3/3 (1.97) |
| dgx2 | s12m | 0/3 (0.33) | 0/3 (0.03) | 3/3 (1.88) | 0/3 (0.04) | 0/3 (0.12) | 3/3 (2.00) |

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

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Worked into the text above: REQ 41498f3b superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (entry of 2026-12-22); the current title of GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde (entry of 2026-12-23 11:03); RSK 380eb6dc-eb38-4046-8884-14b4058d6410 closed and the spike paths (entry of 2026-12-23 13:25). Also stated: "files" (REQ 48bb3b36-18a3-44b9-808d-057d9da561e6) for the former "attachments". Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision (sharded JSONL, width 3) is unchanged.

### 2026-12-23 13:25:28.516+01:00 - RSK outcome and spike paths (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items W4 and O1).

- RSK outcome of 2026-12-22 (FEAT feat-4-spike-cmp, Task 135.130): RSK 380eb6dc-eb38-4046-8884-14b4058d6410 (Inode Exhaustion on Fixed-Inode-Count Filesystems), which `### Consequences` and `### More Information` say is reassessed in the follow-up feature, is closed: the sharded layout avoids it (at most 8 192 shard files).
- `spike/perf/README.md` and other `spike/perf` paths cited above (sections 4 and 14) resolve only at the tag `spike-perf-results`; `spike/` is no longer on `dev`.

### 2026-12-23 11:03:03.773+01:00 - Current titles of linked documents (FEAT feat-22-spec-followup)

A linked document was retitled after acceptance (FEAT feat-4-spike-cmp, Phase 135). The link lines above are as of acceptance and are not changed; the current title is (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, item L1):

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

### 2026-12-22 18:34:54.000+01:00 - Listed REQ superseded (FEAT feat-4-spike-cmp Phase 135)

The REQ listed under `### Requirements` and named in `### Consequences` as needing rewriting in the follow-up feature was superseded in FEAT feat-4-spike-cmp, Phase 135, on 2026-12-21 (Tasks 135.100 and 135.110; see the REQ's `## Notes`). The titles and the wording above are as of acceptance and are not changed.

- REQ 41498f3b-3061-43d1-b910-44cc5d859409: superseded by REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 (Sharded JSONL Storage Layout); its attachment part by REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Attachments by URI).

### 2026-12-21 09:47:00.000+01:00 - Accepted; supersedes DEC a6235507

Accepted by the owner on 2026-12-21 (FEAT feat-4-spike-cmp, Task 130.105); supersedes DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: Storage Layout: One File per Entity, 256 Id-Prefix Shards (Task 130.110).

### 2026-12-20 22:10:48.000+01:00 - Created

Drafted from the owner decision of 2026-12-20 on question D3 (FEAT feat-4-spike-cmp, Task 130.100); awaiting owner acceptance (Task 130.105). Will supersede DEC a6235507 after acceptance.
