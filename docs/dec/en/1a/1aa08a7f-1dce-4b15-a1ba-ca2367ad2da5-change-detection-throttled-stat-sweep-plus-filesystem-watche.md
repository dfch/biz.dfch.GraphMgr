---
classification: null
created: '2026-12-20T22:11:04.528+01:00'
id: 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5
status: accepted
type: dec
updated: '2027-01-01T08:54:48.993+01:00'
version: 1.1.0
---

# Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line

## Context and Problem Statement

Shard files can change outside the API (manual edits, `git pull`, merges), and such changes must reach the in-memory graph whether or not they are staged or committed (DEC 3cccd4cb). DEC 3cccd4cb chose a git-independent in-memory manifest with a debounced recursive watcher plus a periodic poll, for one file per entity. With sharded JSONL (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856) and the graph held in memory (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), the perf spike weighed two options (question D4): A, a stat check of all shards before every read; B, a throttled stat sweep (at most every N ms) plus a filesystem watcher. D4 has no threshold of its own and is weighed on margins and qualitatively (owner decision S3); T6 (stat sweep over all shards at most 2 ms) judges the sweep alone. Failure isolation per line with read-only shards (S7) is a design decision, not measured.

The GraphMgr storage redesign of the 2026-12-13 design discussion (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, files (then called attachments) in separate storage providers) left six questions (D1 to D6) open. The perf spike measured them: FEAT feat-3-spike-base ([issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3)) provided the shared base and the git benchmark M7, FEAT feat-1-spike-cs ([issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1)) the C# / .NET 10 measurements, FEAT feat-2-spike-py ([issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2)) the Python 3.14 measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2`. FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) compared all results in TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, and the owner decided each question on 2026-12-20 (FEAT feat-4-spike-cmp, Decisions Made of 2026-12-20 16:50). The result records and the four TXTs are tagged `spike-perf-results`.

There is no single target host run (owner decision of 2026-12-20). GraphMgr may run on all five measured host runs and on other systems; the five host runs are reference classes: `nxt` (24 logical CPUs, the owner's workstation), `nxt-w8` (`nxt` with 8 workers), `jsys0` (120 logical CPUs, shared with other users), `jsys1` (72 logical CPUs, virtual machine) and `dgx2` (aarch64, 20 cores of two kinds, dedicated). This decision holds on all five host runs; the figures below give the range over the host runs and, where relevant, the weakest host run with its reason. Systems unlike the five host runs are an extrapolation (comparison 5.5).

How to read the figures: sizes s1m and s12m hold 1 million and 12 million entities (synthetic data, node-to-edge ratios 1:3, 1:5 and 1:10); widths 2 and 3 are the shard widths in hex characters. T1 to T7 are the spike thresholds (`spike/perf/README.md` section 14; decision criteria, not gates): T1 cold start until queries work (10 s at s1m, 60 s at s12m), T2 memory after load (2 GiB, 16 GiB), T3 single write p99 without fsync (20 ms, 50 ms), T4 neighbour query p99 (1 ms, 5 ms), T5 2-hop query p99 (50 ms, 500 ms), T6 stat sweep over all shards before a read (2 ms), T7 `git status` and `git add -A` plus `git commit` after 100 changes (2 s / 10 s at s1m, 5 s / 30 s at s12m). "value / limit" above 1.00 is a fail. Every number is a median over the runs and is taken from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d ("comparison" below, with its section number); statements of a cause are labelled inferred or hypothesis, as in the comparison.

## Decision Drivers

- Read latency: the check must not dominate the cost of a read (T6; combined latency of check plus query, comparison 5.3).
- Staleness of reads after a change made outside the API (watcher `notify` and `notify_reload` latency, comparison 5.3).
- Catch uncommitted working-tree edits; git plays no role in deciding whether the in-memory state needs updating (carried forward from DEC 3cccd4cb).
- Network filesystems do not deliver watch events reliably, so a sweep is needed as a safety net (DEC 3cccd4cb); the spike ran on local ext4 only.
- A bounded watch count, and robustness against bulk changes (for example `git pull`) and watcher overflow.
- One invalid line must not block the rest of the store.

## Considered Options

A: stat check of all shards before every read. B: throttled stat sweep plus a filesystem watcher (C# `FileSystemWatcher`, Python `watchdog` and `inotify-simple` measured). C: no detection at runtime, changes outside the API only after a restart (considered and rejected by the owner). The pros and cons are below and in comparison 6.4.

## Decision Outcome

GraphMgr detects changes made outside the API with option B, a throttled stat sweep plus a filesystem watcher, on all five host runs, with failure isolation per line: a shard that contains invalid lines is read-only for the API until it is fixed (S7). A line is invalid only for a local failure (it does not parse, violates its type, lies in the wrong shard, duplicates an id, or contains merge-conflict markers; REQ d20e1a61-7dad-4978-812b-53f35287acf4). An otherwise valid edge whose node is missing, invalid or of a type that is not allowed is a dangling edge: kept, marked and reported, not followed by traversals, and its shard stays writable; its dangling state is re-evaluated as part of node-shard reloads (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6). An entity whose type does not resolve is read-only by itself, not its shard (DEC 5402a723-e5b3-470e-898a-cd19d35ca777). All shard reloads run under the single write lock, together with the API writes (DEC ad34e8d1-ba76-4176-affc-31f843d94961, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). A stat sweep before every read is not possible at the chosen width 3: it fails T6 on every host run in both languages (C# 1.40 to 2.97, Python 3.23 to 6.97 of the 2 ms limit; comparison 6.3), while with option B a read costs only the query and the staleness of an external change is bounded by the watcher.

Design points (owner decision of 2026-12-20):

- Two non-recursive watchers, on `nodes/` and `edges/` (as measured in M4c).
- Debounce of 100 to 300 ms (carried forward from DEC 3cccd4cb; not measured).
- Stat before hash (carried forward from DEC 3cccd4cb).
- Reload only the changed shard, and update that shard's rows of the SQL index (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
- Ignore the own writes (for example by the recorded stat values of the written shard).
- A full sweep on a watcher overflow or error, and for bulk changes (for example `git pull`).
- The throttle interval is a setting; one sweep costs about 2.5 to 5.9 ms at width 3 (comparison 5.5).
- Failure isolation per line, with a shard that contains invalid lines read-only for the API until fixed (S7); only local failures of a line make it invalid, and dangling edges do not make their shard read-only (owner decision of 2026-12-24, option B, which replaced the cross-shard edge re-validation decided earlier that day). This replaces the per-file isolation of DEC 3cccd4cb.

### Consequences

- Read cost is the query alone; with option A a read guarded by the sweep would cost about 3.4 to 4.5 ms at p99 in C# and 6.8 to 16.5 ms in Python on `nxt` at width 3 (sums of separately measured parts, an approximation; comparison 5.3).
- Staleness of external changes (comparison 5.3, C# `FileSystemWatcher`): the event (`notify`) arrives at p99 within 0.077 to 7.88 ms over the host runs and sizes (below 1 ms in most cells); the event plus the reload of the shard (`notify_reload`) takes at p99 13.5 to 90.5 ms at s1m and 243 to 879 ms at s12m. Writes through the API update the store directly, so staleness concerns only changes made outside the API.
- Weakest host run for staleness: `jsys1` at s12m (`notify_reload` p99 up to 879 ms; `jsys0` up to 840 ms, `dgx2` up to 850 ms). The bound is set by the C# reload of one shard, which is much slower than Python's (U5, below).
- If events are lost, staleness is bounded by the throttle interval plus one sweep. On a network filesystem GraphMgr depends on the throttled sweep alone (not measured).
- `FileSystemWatcher` had no buffer overflow in 6 000 events per host run (C# RESULTS 8); the full sweep on overflow is the safety net.
- REQ d20e1a61 (now "Per-Line Parse and Validation Failure Isolation") and REQ fd11706d (now "Change Detection through Two Directory Watches and a Throttled Sweep") were rewritten on 2026-12-21 (FEAT feat-4-spike-cmp, Phase 135). RSK 861a5931 was reassessed on 2026-12-22 and retitled "Missed Watch Events on Network Filesystems and Watcher Overflow" (watch exhaustion no longer applies with two non-recursive watches); it stays open. RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd (Graph Corruption from Out-of-Band Manual Edits) was reassessed against per-line isolation and stays open.
- This DEC supersedes DEC 3cccd4cb as of 2026-12-21 (FEAT feat-4-spike-cmp REQ-005, Task 130.110).

### Confirmation

Owner acceptance of this DEC (FEAT feat-4-spike-cmp, Task 130.105). Not measured and to be confirmed at implementation: the throttle interval, debounce, bulk external changes, network filesystems.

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

- change-detection
- filesystem
- reliability
- perf-spike

## Source

Owner decision of 2026-12-20 on question D4 of the perf spike comparison (FEAT feat-4-spike-cmp, Task 120.120; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d section 6.4 "Owner decision"; S7 recorded in FEAT feat-3-spike-base).

## Related Artifacts

### Requirements

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: Single Writer Lock

### Decisions

- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: Change Detection: Git-Independent Filesystem Manifest with Hybrid Watch and Poll

  Superseded by this DEC as of 2026-12-21 (Task 130.110).

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards

  Tied to this DEC: the throttled sweep plus watcher is what makes shard width 3 possible.

- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

### Goals

- GOL 0503a9d2-0a80-4369-a295-ed978e3e4bef: Detect and Absorb Changes Made Outside the API

### Risks

- RSK 861a5931-fe72-4075-b9fd-372910de624e: Missed Watch Events on Network Filesystems and Watcher Overflow
- RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd: Graph Corruption from Out-of-Band Manual Edits

## Pros and Cons

### Option 1: A, stat check of all shards before every read

Pros: never stale; no watcher. Cons: adds the sweep to every read and fails T6 at width 3 on every host run (C# 1.40 to 2.97 of the limit); it grows with the shard count; at width 2 it passes T6 (C# at most 0.16), but width 2 fails T3 at s12m (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).

### Option 2: B, throttled stat sweep plus watcher (chosen)

Pros: read cost unchanged; staleness bounded by the watcher (event p99 mostly below 1 ms; event plus reload up to 879 ms at s12m in C#) and, if events are lost, by the throttle interval; the sweep remains the safety net for missed events and network filesystems. Cons: stale reads are possible for external changes; watcher event handling, debounce and own-write suppression must be maintained.

### Option 3: C, no detection at runtime

Rejected: changes made outside the API would only be seen after a restart.

## More Information

### Carried forward from DEC 3cccd4cb

The following parts of DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef were not decided again by the spike and stay valid (FEAT feat-4-spike-cmp REQ-004, REQ-005 and Design Notes "Expected DECs", as amended on 2026-12-20). Quotes are verbatim; the note after each states its status under this DEC.

- Git-independent detection. DEC 3cccd4cb, `## Decision Outcome`: "Detection is pure filesystem content tracking, completely decoupled from git." DEC 3cccd4cb, `## Decision Drivers`: "Git is demoted to history/audit only; it plays no role in deciding whether the index needs updating." Status: valid; it also covers the in-memory objects (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
- Stat before hash. DEC 3cccd4cb, `## Decision Outcome`: "Verification is two-stage: a cheap stat() pre-filter (mtime + size) before paying for a full content hash, and a fast non-cryptographic hash (xxHash-class; this is not a security use case)." Status: valid, per shard file.
- Watcher debounce. DEC 3cccd4cb, `## Decision Outcome`: "(1) a recursive OS-level watchdog, debounced by roughly 100-300 ms to absorb editor save-as-rename patterns and bulk merge churn;" Status: the debounce of 100 to 300 ms is carried into the design points (not measured); "recursive" is replaced by two non-recursive watchers on `nodes/` and `edges/`.
- Shard-level watch bound. DEC 3cccd4cb, `## Decision Outcome`: "on Linux the inotify watches are held at the shard-directory level only, so the watch count is bounded by shard count;" Status: the principle (the watch count does not grow with the entity count) is carried forward; with sharded JSONL the shards are files in two directories, so the bound is now two watches.
- In-memory manifest. DEC 3cccd4cb, `## Decision Outcome`: "An in-memory manifest of the form { path -> (mtime, size, content_hash) } is the single source for "did this change"." DEC 3cccd4cb, `### Consequences`: "The manifest is held in memory only (see the derived-state decision); the full-tree walk at startup repopulates it." Status: valid, with one entry per shard file (8 192 at width 3); rebuilt on every start (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, no cache).

Because the watcher option is chosen, the watch bound and the manifest are carried forward, not recorded as open questions.

Replaced, not carried forward: per-file failure isolation. DEC 3cccd4cb, `## Decision Outcome`: "A parse or schema-validation failure on one file is a non-raising, per-file condition: that entity is marked invalid/stale, everything else syncs normally, and the file is retried on its next detected change." Under this DEC the isolation is per line, and a shard that contains invalid lines is read-only for the API until fixed (S7). The periodic poll of DEC 3cccd4cb becomes the throttled stat sweep.

### Open questions

- The throttle interval (a setting): its value is not decided; its cost is one sweep (about 2.5 to 5.9 ms at width 3).
- How own writes are recognised (for example by the recorded stat values of the written shard) is a design point to be verified at implementation.
- Behaviour on network filesystems (sweep only): not measured.

### Unexplained finding U5 (bounds staleness)

The C# reload of one shard is much slower than Python's at s12m (comparison 6.0, register U5; C# RESULTS 3.8, Python RESULTS 3.14): on `nxt` at width 3, M4b C# `st` p50 20.1 to 42.6 ms and p99 284 to 412 ms against Python `cpython-st` p50 0.991 to 2.41 ms and p99 16.10 to 19.46 ms; the p99 factor C# / Python is 16 to 34 over all host runs and both sizes; M4c `fsw` `notify_reload` p99 up to 879 ms at s12m. It decides no verdict (D4 has no threshold), but it bounds the staleness of external changes in C# to the order of the M4c `notify_reload` p99. At s1m the absolute values are small (C# p99 at most 41.0 ms), but the factor is as large as at s12m. Hypotheses (not measured): GC pauses with about 12 million live objects in the C# heap (workstation GC, `st`), or the cost of rebuilding the index entries of the reloaded shard. Possible diagnostic follow-up (named, not decided): an M4b rerun with GC event counters, or with `par-sgc` (server GC). None of U1 to U4 decides a D4 value.

### Not covered

Network filesystems and polling (the spike ran on local ext4 only); the throttle interval; debounce; many simultaneous external changes (bulk `git pull`); mixed concurrent read and write load; the background load of the host runs (comparison 6.4 and 8).

### Evidence by host run (C# `FileSystemWatcher`, comparison 5.3 and 5.5; p99 ranges over ratios and widths)

| Host run | Size | One stat sweep w3 (ms, p50 to p99) | T6 `cs st` w3 (worst value / limit) | `notify` p99 (ms) | `notify_reload` p99 (ms) |
|---|---|---:|---:|---:|---:|
| nxt | s1m | 2.49 to 3.39 | 1.70 | 0.203 to 0.472 | 15.8 to 73.4 |
| nxt | s12m | 2.56 to 3.63 | 1.81 | 0.292 to 0.442 | 243 to 704 |
| nxt-w8 | s1m | 2.55 to 2.85 | 1.43 | 0.319 to 0.646 | 17.0 to 65.0 |
| nxt-w8 | s12m | 2.53 to 2.79 | 1.40 | 0.300 to 0.722 | 275 to 685 |
| jsys0 | s1m | 4.31 to 5.15 | 2.58 | 0.290 to 0.834 | 14.3 to 90.5 |
| jsys0 | s12m | 4.33 to 5.93 | 2.97 | 0.121 to 0.602 | 360 to 840 |
| jsys1 | s1m | 2.75 to 3.20 | 1.60 | 0.077 to 0.700 | 13.5 to 84.0 |
| jsys1 | s12m | 2.75 to 3.55 | 1.78 | 0.082 to 7.88 | 372 to 879 |
| dgx2 | s1m | 3.78 to 3.94 | 1.97 | 0.396 to 0.575 | 17.5 to 70.9 |
| dgx2 | s12m | 3.82 to 4.00 | 2.00 | 0.589 to 0.755 | 318 to 850 |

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

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Worked into the text above: the REQs rewritten (entry of 2026-12-22) and their current titles and the current title of RSK 861a5931-fe72-4075-b9fd-372910de624e (entry of 2026-12-23 11:03); the RSK reassessment and the spike paths (entry of 2026-12-23 13:25); local failures only, dangling edges, reloads under the single write lock (entry of 2026-12-24 23:54, which replaced the cross-shard re-validation of the entry of 2026-12-24 23:30). Also stated from decisions in force elsewhere: an entity whose type does not resolve is read-only by itself, not its shard (DEC 5402a723-e5b3-470e-898a-cd19d35ca777). Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision (option B, failure isolation per line) is unchanged.

### 2026-12-24 23:54:00.000+01:00 - Dangling edges replace the cross-shard re-validation (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed. The mechanism of the entry of 2026-12-24 23:30:10 is replaced by owner decision of 2026-12-24 (FEAT feat-22-spec-followup, Task 169.170; option B): failure isolation per line and the read-only shard now apply to local failures of a line only (it does not parse, violates its type, lies in the wrong shard, duplicates an id; merge-conflict markers; REQ d20e1a61-7dad-4978-812b-53f35287acf4). An otherwise valid edge whose node is missing, invalid or of a type that is not allowed is a dangling edge: kept, marked and reported, not followed by traversals, its shard writable; its status is re-evaluated as part of node-shard reloads (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Dangling Edges). All shard reloads run under the single write lock (REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2). This stays within the decision of this DEC (failure isolation per line, a shard with invalid lines read-only).

### 2026-12-24 23:30:10.000+01:00 - Cross-shard edge re-validation (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed. Refinement of "read-only for the API until it is fixed (S7)" by owner decision of 2026-12-24 (FEAT feat-22-spec-followup, Tasks 167.100 and 168.110): when the reload of a node shard removes, restores, changes or invalidates a node, the edge lines that reference it are re-validated in every shard, as part of the reload and under the single writer lock, so an edge shard can become read-only or be released without a change of its own file (REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6: Cross-Shard Edge Re-Validation on Node Change; REQ d20e1a61-7dad-4978-812b-53f35287acf4). This stays within the decision of this DEC: failure isolation per line, a shard with invalid lines read-only.

### 2026-12-23 13:25:28.516+01:00 - RSK outcome and spike paths (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items W3 and O1).

- RSK reassessment of 2026-12-22 (FEAT feat-4-spike-cmp, Task 135.130), which `### Consequences` announced for the follow-up feature: RSK 861a5931-fe72-4075-b9fd-372910de624e was retitled "Missed Watch Events on Network Filesystems and Watcher Overflow" (watch exhaustion no longer applies with two non-recursive watches) and stays open; RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd (Graph Corruption from Out-of-Band Manual Edits) was reassessed against per-line isolation and stays open.
- `spike/perf/README.md` and other `spike/perf` paths cited above resolve only at the tag `spike-perf-results`; `spike/` is no longer on `dev`.

### 2026-12-23 11:03:03.773+01:00 - Current titles of linked documents (FEAT feat-22-spec-followup)

Linked documents were retitled after acceptance (FEAT feat-4-spike-cmp, Phase 135). The link lines above are as of acceptance and are not changed; the current titles are (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items L2 and L3):

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: Per-Line Parse and Validation Failure Isolation
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: Change Detection through Two Directory Watches and a Throttled Sweep
- RSK 861a5931-fe72-4075-b9fd-372910de624e: Missed Watch Events on Network Filesystems and Watcher Overflow

### 2026-12-22 18:34:54.000+01:00 - Listed REQs rewritten (FEAT feat-4-spike-cmp Phase 135)

The REQs listed under `### Requirements` and named in `### Consequences` as needing rewriting in the follow-up feature were rewritten in FEAT feat-4-spike-cmp, Phase 135, on 2026-12-21 (Tasks 135.100 and 135.110; see each REQ's `## Notes`). The titles and the wording above are as of acceptance and are not changed.

- REQ d20e1a61-7dad-4978-812b-53f35287acf4: rewritten, now "Per-Line Parse and Validation Failure Isolation".
- REQ fd11706d-0152-4319-aa9c-d9bb6935abed: rewritten, now "Change Detection through Two Directory Watches and a Throttled Sweep".

### 2026-12-21 09:47:00.000+01:00 - Accepted; supersedes DEC 3cccd4cb

Accepted by the owner on 2026-12-21 (FEAT feat-4-spike-cmp, Task 130.105); supersedes DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: Change Detection: Git-Independent Filesystem Manifest with Hybrid Watch and Poll (Task 130.110).

### 2026-12-20 22:10:48.000+01:00 - Created

Drafted from the owner decision of 2026-12-20 on question D4 (FEAT feat-4-spike-cmp, Task 130.100); awaiting owner acceptance (Task 130.105). Will supersede DEC 3cccd4cb after acceptance.
