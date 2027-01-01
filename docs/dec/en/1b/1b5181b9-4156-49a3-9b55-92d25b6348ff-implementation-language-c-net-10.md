---
classification: null
created: '2026-12-20T22:11:00.195+01:00'
id: 1b5181b9-4156-49a3-9b55-92d25b6348ff
status: accepted
type: dec
updated: '2027-01-01T08:54:49.502+01:00'
version: 1.1.0
---

# Implementation Language: C# / .NET 10

## Context and Problem Statement

GraphMgr needs one implementation language for the core library (the single write path), the REST API and the MCP server. At the time of the decision the repository scaffold was Python with uv, and SpecMgr, the closest existing system, is Python. The perf spike measured the same workload in C# / .NET 10 and Python 3.14 with all their load variants side by side, none chosen as representative of its language (question D1).

The GraphMgr storage redesign of the 2026-12-13 design discussion (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, files (then called attachments) in separate storage providers) left six questions (D1 to D6) open. The perf spike measured them: FEAT feat-3-spike-base ([issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3)) provided the shared base and the git benchmark M7, FEAT feat-1-spike-cs ([issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1)) the C# / .NET 10 measurements, FEAT feat-2-spike-py ([issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2)) the Python 3.14 measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2`. FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) compared all results in TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, and the owner decided each question on 2026-12-20 (FEAT feat-4-spike-cmp, Decisions Made of 2026-12-20 16:50). The result records and the four TXTs are tagged `spike-perf-results`.

There is no single target host run (owner decision of 2026-12-20). GraphMgr may run on all five measured host runs and on other systems; the five host runs are reference classes: `nxt` (24 logical CPUs, the owner's workstation), `nxt-w8` (`nxt` with 8 workers), `jsys0` (120 logical CPUs, shared with other users), `jsys1` (72 logical CPUs, virtual machine) and `dgx2` (aarch64, 20 cores of two kinds, dedicated). This decision holds on all five host runs; the figures below give the range over the host runs and, where relevant, the weakest host run with its reason. Systems unlike the five host runs are an extrapolation (comparison 5.5).

How to read the figures: sizes s1m and s12m hold 1 million and 12 million entities (synthetic data, node-to-edge ratios 1:3, 1:5 and 1:10); widths 2 and 3 are the shard widths in hex characters. T1 to T7 are the spike thresholds (`spike/perf/README.md` section 14; decision criteria, not gates): T1 cold start until queries work (10 s at s1m, 60 s at s12m), T2 memory after load (2 GiB, 16 GiB), T3 single write p99 without fsync (20 ms, 50 ms), T4 neighbour query p99 (1 ms, 5 ms), T5 2-hop query p99 (50 ms, 500 ms), T6 stat sweep over all shards before a read (2 ms), T7 `git status` and `git add -A` plus `git commit` after 100 changes (2 s / 10 s at s1m, 5 s / 30 s at s12m). "value / limit" above 1.00 is a fail. Every number is a median over the runs and is taken from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d ("comparison" below, with its section number); statements of a cause are labelled inferred or hypothesis, as in the comparison.

## Decision Drivers

- The spike thresholds T1 to T5 of the chosen in-memory model (objects, model (a); DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9) at the chosen shard width 3 (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856), on all five host runs.
- Memory per entity, which bounds the store size a host can hold (T2).
- Parallel load and schema validation at start without a process pool or a memory penalty.
- The non-performance criteria of the comparison (comparison 6.1): library ecosystem (MCP SDK, REST framework, embeddings, JSON Schema, SQLite), availability of free-threaded 3.14t wheels, libraries that failed the fixture check (none in either language), fit with SpecMgr and the current toolchain (Python, uv), maintainability, deployment.
- The owner's preference, the open owner input of the comparison draft (decided 2026-12-20: C#).

## Considered Options

C# / .NET 10 with the variants `st` (single-threaded), `par` (parallel load) and `par-sgc` (parallel load with server GC, an extra run labelled as a deployment setting), against Python 3.14 with the GIL build and orjson (`cpython-st`, `cpython-pp` with a process pool) and the free-threaded build 3.14t with stdlib `json` (`cpython-ft-st`, `cpython-ft-tp`); `cpython-st-slots` and `cpython-st-json` were measured for information. The pros and cons are below and in comparison 6.1.

## Decision Outcome

GraphMgr is implemented in C# / .NET 10 on all five host runs: the store is loaded with the parallel loader (`par`), single-threaded paths use `st`, and server GC (`par-sgc`) is a deployment setting on many-core hosts. C# passes T1 to T5 of model (a) at width 3 on every host run except T3 on `jsys1` at s12m (unexplained finding U1, which affects Python alike), while Python fails T5 at ratio 10 on every host run and T4 at s12m ratio 10 on four of five, and its free-threaded variants fail T2 at s12m on every host run (comparison 6.1). The owner's preference is C#.

- Range over the host runs (C#, comparison 6.1 and 5.5): T1 (a) `cs par` at s12m 0.15 (`jsys0`) to 0.41 (`jsys1`) of the limit, 7.67 to 24.51 s; T2 (a) `cs par` at most 0.43 of the limit; T4 and T5 (a) `cs st` at most 0.28 of the limit; the objects need about 340 to 470 bytes per entity (comparison 7.4).
- Weakest host run: `jsys1` (virtual machine with a slow cold page cache, comparison 7.7). `cs par` passes T1 there (0.41 at s12m), but `cs st` fails cold T1 at s1m (3 of 6 cells, up to 1.70 of the limit; comparison 6.2), so single-threaded cold loads are avoided; T3 (a) `cs st` at width 3 fails at s12m in 2 of 3 cells (up to 1.26 of the limit; U1).
- Server GC: with workstation GC, `par` with NJsonSchema fails the T1 information values on `jsys0`, `jsys1` and `dgx2` at s12m, while `par-sgc` passes (comparison 5.5, C# RESULTS 6.3). `par-sgc` is a deployment setting, not the default.

### Consequences

- A second toolchain (.NET SDK) next to uv. The Python/uv scaffold was replaced by the .NET solution in FEAT feat-25-ci-foundation; Python stays only for CI tooling (the gate scripts and specmgr).
- Embeddings: a Python sidecar is rejected (owner decision of 2026-12-23); the search design over name and description is open ([issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26)).
- Hard graph algorithms: the networkx layering of DEC 4a3b078a becomes "a .NET graph library or own code". Open question (recorded with the carried-forward parts of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
- Libraries for the other decisions are C# libraries: JsonSchema.Net for validation (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9), Microsoft.Data.Sqlite for the optional query index (bundled SQLite 3.54.0 in the spike; comparison 7.1), `FileSystemWatcher` for change detection (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5). Versions are those of the spike and must be checked again at implementation start (comparison 6.1).
- On the measured criteria the decision does not rest on an unexplained finding; on `jsys1` the T3 fails at width 3 (U1) concern both languages alike (comparison 6.1).

### Confirmation

Owner acceptance of this DEC (FEAT feat-4-spike-cmp, Task 130.105). At implementation, the thresholds T1 to T5 can be checked again against the implementation with the spike datasets (not decided here).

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

- language
- dotnet
- perf-spike

## Source

Owner decision of 2026-12-20 on question D1 of the perf spike comparison (FEAT feat-4-spike-cmp, Task 120.120; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d section 6.1 "Owner decision").

## Related Artifacts

### Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits

## Pros and Cons

### Option 1: C# / .NET 10 (chosen)

Pros: passes T1 to T5 of model (a) at width 3 on every host run except T3 on `jsys1` at s12m (U1); about a third of Python's memory per entity (C# about 340 to 470 bytes, `py cpython-st` about 1 200, the free-threaded variants about 1 900; comparison 7.4); the highest s12m PSS peak of any C# job is 12.84 to 13.05 GiB (0.80 to 0.82 of 16 GiB, in M6 `sqlite-mem`); parallel load and validation without a process pool; `par-sgc` as deployment setting where validation runs in parallel at start; official .NET MCP SDK; ASP.NET Core in the SDK; static typing; one compiled artifact. Cons: a second toolchain next to SpecMgr's Python and uv; embeddings need a native runtime (ONNX Runtime) or a Python sidecar; workstation-GC contention on many-core hosts (`par` with NJsonSchema on `jsys0`, `jsys1` and `dgx2` at s12m; C# RESULTS 6.3).

### Option 2: Python 3.14 (`cpython-st` / `cpython-pp`; free-threaded 3.14t)

Pros: the toolchain and language of SpecMgr; Python-first ecosystem for MCP and embeddings (fastembed, sentence-transformers); `cpython-pp` passes T1 (a) on every host run (at most 0.97 of the limit, `jsys1`, borderline) and with `jsonschema-rs` or `fastjsonschema` validates at start within T1; `cpython-st` passes T2 (a) on every host run (0.84 of the limit at s12m). Cons: T5 (a) `cpython-st` fails at ratio 10 at both sizes on every host run (1.24 to 2.07 of the limit) and T4 (a) at s12m ratio 10 on every host run except `jsys0` (1.15 to 1.93); inferred from comparison 4.8 and 3.2, a steady cost difference (Python spends several times more per visited node), not an unexplained finding (owner decision of 2026-12-20); T2 (a) of `cpython-pp` fails at s1m on `jsys0` (6 of 6, 1.34) and `jsys1` (1 of 6) and at s12m on `jsys0` (1 of 6), because T2 counts the PSS peak of up to 120 workers; the free-threaded build runs with stdlib `json` (orjson has no cp314t wheel) and fails T2 at s12m on every host run (`cpython-ft-st` 1.34 of the limit, `cpython-st-json` 1.14); the highest s12m PSS peak of a Python job is 21.64 to 24.26 GiB (1.35 to 1.52 of 16 GiB, free-threaded variants; comparison 7.4).

## More Information

### Carried forward

Nothing is carried forward; this DEC supersedes no DEC (FEAT feat-4-spike-cmp, Design Notes "Expected DECs"). DEC 4a3b078a states under `### Consequences`: "The serialization format of the entity files, the programming language, and the watcher library remain open choices that this decision does not constrain." This DEC settles the programming language; DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 settles the serialization format (JSONL) and DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 the watcher.

### Open questions (consequences, not decided here)

- Second toolchain: the .NET SDK next to uv; the Python/uv scaffold was replaced by the .NET solution in FEAT feat-25-ci-foundation, and Python stays only for CI tooling.
- Embeddings: a Python sidecar is rejected (owner decision of 2026-12-23); the search design is open ([issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26)). Embedding computation and rebuild time were not measured (comparison 8).
- Hard graph algorithms: a .NET graph library or own code instead of networkx (see DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).

### Unexplained findings and not covered

- U1 (comparison 6.0): the M3 write p99 tail without fsync at width 2 in both languages, and some cells at width 3 on `jsys1`; it does not separate the languages. U2 concerns the SQLite-only model only, which is rejected (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9). U5 (the C# single-shard reload is much slower than Python's at s12m) decides no verdict and bounds the staleness of change detection in C# (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
- Not covered (comparison 6.1 and 8): embeddings, the REST and MCP layers, storage providers and files, mixed concurrent read and write load; library maturity and maintainability are assessed, not measured; the background load of the host runs (`nxt` and `nxt-w8` under owner load, `jsys0` with other users, `jsys1` a VM; comparison 7.6).

### Evidence by host run (C#, comparison 6.1 and 5.5)

| Host run | T1 (a) `cs par` s12m (s; value / limit) | T2 (a) `cs par` worst s12m | T4 / T5 (a) `cs st` worst s12m | Python `cpython-st` T4 / T5 worst s12m |
|---|---:|---:|---:|---:|
| nxt | 9.06 to 17.05 (0.15 to 0.28) | 0.37 | 0.18 / 0.27 | 1.15 / 1.98 |
| nxt-w8 | 8.16 to 10.89 (0.14 to 0.18) | 0.37 | 0.18 / 0.25 | 1.26 / 1.64 |
| jsys0 | 7.67 to 9.23 (0.13 to 0.15) | 0.43 | 0.16 / 0.28 | 0.88 / 1.49 |
| jsys1 | 21.47 to 24.51 (0.36 to 0.41) | 0.36 | 0.16 / 0.25 | 1.56 / 1.71 |
| dgx2 | 7.89 to 10.92 (0.13 to 0.18) | 0.38 | 0.15 / 0.25 | 1.87 / 1.71 |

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

Owner rule of 2026-12-31: an accepted DEC states the decision in force in its own text, and `## Updates` is only the log. Worked into the text above: the spike paths, the Python/uv scaffold (since replaced by the .NET solution in FEAT feat-25-ci-foundation) and the rejected Python sidecar with the search design in issue #26 (entry of 2026-12-23 13:25). Also stated: "files" for the former "attachments". Where an entry below says that the text above is as of acceptance or not changed, that no longer holds. The decision (C# / .NET 10) is unchanged.

### 2026-12-23 13:25:28.516+01:00 - Spike paths and search design (FEAT feat-22-spec-followup)

The body above is as of acceptance and is not changed (TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, items O1 and W5).

- `spike/perf/README.md` and other `spike/perf` paths cited above resolve only at the tag `spike-perf-results`; `spike/` is no longer on `dev`.
- AGENTS.md "Project state" was updated in FEAT feat-22-spec-followup; the Python/uv scaffold stays a placeholder until the implementation feature replaces it.
- Embeddings ("ONNX Runtime or a Python sidecar"): the Python sidecar is rejected (owner decision of 2026-12-23); the search design is tracked in [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26).

### 2026-12-21 09:47:00.000+01:00 - Accepted

Accepted by the owner on 2026-12-21 (FEAT feat-4-spike-cmp, Task 130.105). This DEC supersedes no DEC.

### 2026-12-20 22:10:48.000+01:00 - Created

Drafted from the owner decision of 2026-12-20 on question D1 (FEAT feat-4-spike-cmp, Task 130.100); awaiting owner acceptance (Task 130.105).
