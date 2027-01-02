---
classification: null
created: '2026-12-20T22:11:05.876+01:00'
id: 9bfe464d-7e78-42f9-8a59-c8467cfcb92f
status: accepted
type: dec
updated: '2027-01-01T08:54:50.056+01:00'
version: 1.1.0
---

# Git Workflow: Commits at Stable States by the User, Feasible with Limits

## Context and Problem Statement

DEC 4a3b078a required that every API-driven write produce exactly one git commit (REQ d851888c). The 2026-12-13 design discussion replaced this with a workflow in which GraphMgr does not commit: the user commits at stable states, and GraphMgr only rewrites shard files (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856). The workflow itself was agreed in that discussion and is recorded here as context, not re-decided. The perf spike checked whether it is feasible at 1 million and 12 million entities (question D6, owner decision S6: answered as feasible, feasible with limits, or not feasible, per host run), with the git benchmark M7 and threshold T7 (`git status`, and `git add -A` plus `git commit`, after 100 changes: at most 2 s / 10 s at s1m and 5 s / 30 s at s12m; both parts must pass).

The GraphMgr storage redesign of the 2026-12-13 design discussion (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, files (then called attachments) in separate storage providers) left six questions (D1 to D6) open. The perf spike measured them: FEAT feat-3-spike-base ([issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3)) provided the shared base and the git benchmark M7, FEAT feat-1-spike-cs ([issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1)) the C# / .NET 10 measurements, FEAT feat-2-spike-py ([issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2)) the Python 3.14 measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2`. FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) compared all results in TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, and the owner decided each question on 2026-12-20 (FEAT feat-4-spike-cmp, Decisions Made of 2026-12-20 16:50). The result records and the four TXTs are tagged `spike-perf-results`.

There is no single target host run (owner decision of 2026-12-20). GraphMgr may run on all five measured host runs and on other systems; the five host runs are reference classes: `nxt` (24 logical CPUs, the owner's workstation), `nxt-w8` (`nxt` with 8 workers), `jsys0` (120 logical CPUs, shared with other users), `jsys1` (72 logical CPUs, virtual machine) and `dgx2` (aarch64, 20 cores of two kinds, dedicated). This decision holds on all five host runs; the figures below give the range over the host runs and, where relevant, the weakest host run with its reason. Systems unlike the five host runs are an extrapolation (comparison 5.5).

How to read the figures: sizes s1m and s12m hold 1 million and 12 million entities (synthetic data, node-to-edge ratios 1:3, 1:5 and 1:10); widths 2 and 3 are the shard widths in hex characters. T1 to T7 are the spike thresholds (`spike/perf/README.md` section 14; decision criteria, not gates): T1 cold start until queries work (10 s at s1m, 60 s at s12m), T2 memory after load (2 GiB, 16 GiB), T3 single write p99 without fsync (20 ms, 50 ms), T4 neighbour query p99 (1 ms, 5 ms), T5 2-hop query p99 (50 ms, 500 ms), T6 stat sweep over all shards before a read (2 ms), T7 `git status` and `git add -A` plus `git commit` after 100 changes (2 s / 10 s at s1m, 5 s / 30 s at s12m). "value / limit" above 1.00 is a fail. Every number is a median over the runs and is taken from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d ("comparison" below, with its section number); statements of a cause are labelled inferred or hypothesis, as in the comparison.

## Decision Drivers

- Git-trackable, reviewable history of the graph data (GOL 1585066f; DEC 2c4a32c5).
- An API write rewrites only the affected shard (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856) and updates the in-memory state (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9); in the agreed workflow git is not part of the API write path.
- The time of `git status` and `git add -A` plus `git commit` per stable state at s1m and s12m (T7 and its extrapolation to larger stable states, comparison 5.4).
- No assumed change volume per stable state (owner decision of 2026-12-20).

## Considered Options

The spike checked one workflow, commits at stable states made by the user, for feasibility: feasible, feasible with limits (naming them), or not feasible. The replaced alternative is the "one git commit per API write" of DEC 4a3b078a. The pros and cons are below and in comparison 6.6.

## Decision Outcome

The agreed workflow, git commits at stable states made by the user (GraphMgr does not commit), is feasible with limits on all five host runs, without an assumed change volume per stable state. T7 at 100 changes passes in all 45 cells (5 host runs, 3 configurations, 3 ratios) with value / limit at most 0.117 (comparison 6.6). The limits, from a shard-saturation model and labelled inferred (information, not a verdict; comparison 5.4): at s1m no change volume reaches a T7 time on any host run (the worst case, every shard changed, is at most 0.72 of the limit); at s12m a T7 time is reached at about 5 300 (`nxt`) to 20 600 (`dgx2`, extrapolated) changes per stable state, and a stable state that changes every shard file exceeds both T7 times on every host run (1.10 to 2.48 times the limit).

- Range over the host runs at s12m, width 3 (comparison 5.4): smallest change volume at which a T7 part reaches its limit 5 321 (`nxt`), 5 389 (`nxt-w8`), 7 439 (`jsys0`), 16 847 (`jsys1`, extrapolated), 20 616 (`dgx2`, extrapolated); over the ratios about 5 300 to 7 000 (`nxt`), 5 400 to 7 000 (`nxt-w8`), 7 400 to 9 200 (`jsys0`), 16 800 to 20 900 (`jsys1`) and 20 600 to 28 900 (`dgx2`) changes. Every shard changed: `status` up to 7.4 s (`dgx2`) to 11.9 s (`nxt`), `add` + `commit` up to 41.8 s (`dgx2`) to 74.5 s (`nxt`).
- Weakest host run for git: `nxt` (the owner's workstation; 5 321 changes, `add` + `commit` at ratio 10; worst case 2.48 times the limit), with `nxt-w8` close to it.
- The volumes are information: no change volume per stable state is assumed. Commit at smaller stable states on large stores (comparison 5.5).

### Consequences

- GraphMgr never runs `git commit`; the "one git commit per API write" part of DEC 4a3b078a is replaced. REQ d851888c (one git commit per API write) is superseded by REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (Operation Without Git) as of 2026-12-21 (FEAT feat-4-spike-cmp, Phase 135), and AGENTS.md states that GraphMgr runs no git commands.
- Change detection must absorb bulk external changes such as `git pull` with a full sweep (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
- Mitigations for large stable states on large stores, named and not decided (comparison 6.6): commit more often (smaller stable states); enable `core.untrackedCache` or `core.fsmonitor` (pinned off in M7); split the repository.
- This DEC and DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 together supersede DEC 4a3b078a as of 2026-12-21 (FEAT feat-4-spike-cmp REQ-005, Task 130.110); this DEC replaces its "one git commit per API write" part.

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

- git
- workflow
- perf-spike

## Source

Owner decision of 2026-12-20 on question D6 of the perf spike comparison (FEAT feat-4-spike-cmp, Task 120.120; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d section 6.6 "Owner decision"; S6 recorded in FEAT feat-3-spike-base).

## Related Artifacts

### Requirements

- REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37: Operation Without Git
- REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b: One Git Commit per API Write

  Superseded by REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 as of 2026-12-21.

### Decisions

- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: Derived State and Query Layer: Full Rebuild on Startup, SQLite with sqlite-vec

  Superseded by this DEC together with DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 as of 2026-12-21 (Task 130.110).

- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start

  Supersedes DEC 4a3b078a together with this DEC.

- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

### Goals

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

## Pros and Cons

### Option 1: commits at stable states by the user (chosen; feasible with limits)

Pros: git is not part of the API write path; T7 at 100 changes passes everywhere (at most 0.117 of the limit); at s1m no stable state reaches a T7 time; one commit per stable state gives reviewable history at the user's granularity. Cons: at s12m a stable state of about 5 300 to 28 900 changes (depending on host run and ratio; inferred) reaches a T7 time, and a stable state that changes every shard takes up to 7.4 to 11.9 s for `status` and 41.8 to 74.5 s for `add` + `commit`; history granularity depends on the user.

### Option 2: one git commit per API write (DEC 4a3b078a, replaced)

Replaced by the 2026-12-13 design discussion (context, not re-decided and not measured by the spike).

## More Information

### Carried forward

Nothing is carried forward from DEC 4a3b078a by this DEC (FEAT feat-4-spike-cmp, Design Notes "Expected DECs"); its still-valid parts are carried forward by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9. The part replaced by this DEC, DEC 4a3b078a `## Decision Outcome`: "every API-driven write produces exactly one git commit." Also `## Decision Drivers`: "Concurrency control and audit: in-process locking around API writes, one git commit per API write, one shared core library so REST and MCP never duplicate business logic." Only "one git commit per API write" is replaced; the in-process locking and the shared core library are carried forward by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9.

### Method of the limits (comparison 5.4, inferred)

The M7 changes are uniform over all entities without replacement, so several changes can fall into one shard file, and git works per changed file: the git cost follows the expected number of changed shard files per kind, `S * (1 - exp(-n_k / S))` with `S` = 4 096 at width 3, which saturates at 8 192 files in total. The model `t(n) = a + b * D(n)` is fitted per host run, size, ratio and width through the measured medians at 1 and 10 000 changes and reproduces the 100 point within 0.06 of the T7 limit. A volume above 10 000 changes is an extrapolation. It replaces the linear interpolation of the comparison draft (about 7 300 to 12 500 changes at s12m), which did not account for several changes falling into one shard file.

### Unexplained findings and not covered

- No unexplained finding of the register (U1 to U5) affects this decision (comparison 6.6).
- Not covered (comparison 6.6 and 8): M7 `gc` was measured at s1m only; git at width 2 for s12m; the growth of `.git` over many stable states; the model assumes changes spread uniformly over the entities, while real stable states may concentrate on fewer shards (cheaper) or touch more per change (synthetic data, comparison 7.7); git builds and zlib versions differ per host (comparison 7.7); the background load of the host runs.

### Evidence by host run (comparison 5.4, width 3; inferred, shard-saturation model)

| Host run | Size | Smallest volume at a T7 limit (changes) | `status`, all shards changed (ms; value / limit) | `add` + `commit`, all shards changed (ms; value / limit) |
|---|---|---:|---:|---:|
| nxt | s1m | not reached | 1 217 (0.61) | 7 156 (0.72) |
| nxt | s12m | 5 321 (`add`+`commit`, r10) | 11 934 (2.39) | 74 520 (2.48) |
| nxt-w8 | s1m | not reached | 1 223 (0.61) | 7 149 (0.71) |
| nxt-w8 | s12m | 5 389 (`add`+`commit`, r10) | 11 890 (2.38) | 73 937 (2.46) |
| jsys0 | s1m | not reached | 986 (0.49) | 5 539 (0.55) |
| jsys0 | s12m | 7 439 (`status`, r10) | 10 406 (2.08) | 61 096 (2.04) |
| jsys1 | s1m | not reached | 705 (0.35) | 4 253 (0.43) |
| jsys1 | s12m | 16 847 extrap. (`add`+`commit`, r10) | 7 564 (1.51) | 46 566 (1.55) |
| dgx2 | s1m | not reached | 708 (0.35) | 3 931 (0.39) |
| dgx2 | s12m | 20 616 extrap. (`status`, r10) | 7 368 (1.47) | 41 811 (1.39) |

At s1m the rows cover widths 2 and 3; M7 ran s12m at width 3 only. The worst case is the highest value / limit over the ratios.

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

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Worked into the text above: REQ d851888c superseded by REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (entry of 2026-12-22); the current title of GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde (entry of 2026-12-23 11:03); the spike paths (entry of 2026-12-23 13:25). Also stated: "files" for the former "attachments". Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision (commits at stable states by the user) is unchanged.

### 2026-12-23 13:25:28.516+01:00 - Spike paths (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, item O1): `spike/perf/README.md` and other `spike/perf` paths cited above resolve only at the tag `spike-perf-results`; `spike/` is no longer on `dev`.

### 2026-12-23 11:03:03.773+01:00 - Current titles of linked documents (FEAT feat-22-spec-followup)

A linked document was retitled after acceptance (FEAT feat-4-spike-cmp, Phase 135). The link lines above are as of acceptance and are not changed; the current title is (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, item L1):

- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: Keep Graph Data Precisely Trackable in Version Control

### 2026-12-22 18:34:54.000+01:00 - Listed REQ superseded (FEAT feat-4-spike-cmp Phase 135)

The REQ listed under `### Requirements` and named in `### Consequences` as needing rewriting in the follow-up feature was superseded in FEAT feat-4-spike-cmp, Phase 135, on 2026-12-21 (Tasks 135.100 and 135.110; see the REQ's `## Notes`). The titles and the wording above are as of acceptance and are not changed.

- REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b: superseded by REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 (Operation Without Git).

### 2026-12-21 09:47:00.000+01:00 - Accepted; supersedes DEC 4a3b078a together with DEC d44f7a55

Accepted by the owner on 2026-12-21 (FEAT feat-4-spike-cmp, Task 130.105); supersedes DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: Derived State and Query Layer: Full Rebuild on Startup, SQLite with sqlite-vec, together with DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (Task 130.110); this DEC replaces its "one git commit per API write" part.

### 2026-12-20 22:10:48.000+01:00 - Created

Drafted from the owner decision of 2026-12-20 on question D6 (FEAT feat-4-spike-cmp, Task 130.100); awaiting owner acceptance (Task 130.105). Will supersede DEC 4a3b078a together with DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 after acceptance.
