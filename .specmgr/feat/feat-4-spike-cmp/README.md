---
classification: null
created: '2026-12-13T11:59:45.189+01:00'
id: feat-4-spike-cmp
status: planning
type: feat
updated: '2026-12-17T06:23:39.354+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Comparison and Decisions

## Plan

### Overview

The GraphMgr storage redesign (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, attachments in separate storage providers) leaves six questions open. The performance spike measures them: FEAT feat-3-spike-base (issue #3) provides the shared base and the git benchmark, FEAT feat-1-spike-cs (issue #1) the C# measurements, FEAT feat-2-spike-py (issue #2) the Python measurements. This feature consolidates all results, gives one recommendation per decision and host run, lets the owner choose the target host run, and records the decisions as specmgr DECs.

The questions and the measurements that answer them:

- D1: implementation language (C# / .NET 10 vs Python 3.14): all language measurements, plus the non-performance criteria.
- D2: in-memory model, with three options: (a) objects only (M1, M2, M3, M5), (b) hybrid, objects plus a SQLite index, `:memory:` or file (sums of M1 + M6 build, M2 + M6 memory, M3 + M6w row update; queries from the faster of M5 and M6), (c) SQLite only, `:memory:` or file (M6d, M6w; queries from M6, whose database has the same content).
- D3: shard width (2 vs 3 hex characters): M1, M1b, M3, M4, M4b, M4c, M6d, M6w, M6c, M6c-o at both widths; M7 at both widths for s1m; M5 and M6 do not depend on shard width, and their 3-character results stand for both widths.
- D4: change detection (stat check before every read vs throttled check plus watcher): M4 part (s), M4b, M4c, combined with M5 read latency; decided on margins and qualitatively, without a threshold of its own (owner decision S3).
- D5: cold start (full rebuild on every start vs incremental cache), per D2 model, including the schema-validation library: M1 and M1b vs M6c (SQLite models) and M6c-o (objects loaded from the SQLite cache), with T1 for the cache options judged at 10 changed shards.
- D6: feasibility of the agreed git workflow (commits at stable states by the user) at 1M and 12M entities: M7 with T7; answered as feasible, feasible with limits, or not feasible, per host run (owner decision S6).

### Requirements

- REQ-001: All result records of FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-3-spike-base are consolidated, validated with the result checker of FEAT feat-3-spike-base, and checked for completeness against the expected-record matrix in `spike/perf/README.md`; every missing, stopped, skipped or failed value is listed with its reason.
- REQ-002: A specmgr TXT document "Perf Spike: Comparison" presents, per host run (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`; `dgx2` is delivered by FEAT feat-5-spike-dgx2), all variants and libraries of both languages side by side, including the extra and conditional runs (`par-sgc`, `cpython-st-slots`, `cpython-st-json`) as information, with no representative chosen per language: M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o per language, variant and library; M7 per host run, ratio and shard width; across the dimensions size, ratio and shard width; with the threshold verdicts T1 to T7 and their margins for the three D2 models (hybrid values labelled as an approximation), the scaling over the sizes, and the effect of the worker count (`nxt` vs `nxt-w8`). For D4 it reports the combined latency of a read and the check that guards it, and the staleness of the watcher option; for D6 it states the change volume per stable state that the assessment assumes and extrapolates M7 to it. Differences between the SQLite versions of the two languages are named as a known limitation.
- REQ-003: For each question D1 to D5 and each host run, the comparison states the evidence (measurements, verdicts, margins), the non-performance criteria that apply, the options with pros and cons, what the spike did not cover, and one recommendation per host run; for D6 it states, per host run, whether the agreed workflow is feasible, feasible with limits (naming them) or not feasible, and names possible follow-ups for a negative result without deciding them. Each host run is its own deployment class; there is no overall verdict across host runs. The non-performance criteria for D1 are at least: library ecosystem (MCP SDK, REST framework, embeddings, JSON Schema, SQLite), availability of 3.14t wheels, libraries that failed the fixture check, fit with SpecMgr and the current toolchain (Python, uv), maintainability, deployment, and the owner's preference. For D5, validation cost is weighed without a threshold, and a validation policy (for example only on write and for changed shards) may be proposed. "Not covered" lists at least: for D3, git cost at 2-character shards for s12m; for D4, network filesystems and polling (a driver of DEC 3cccd4cb; the spike runs on local ext4 only); for D5, a binary object snapshot; for all, embeddings, storage providers and attachments.
- REQ-004: After owner review, the owner chooses the target host run (deployment class); the choice is recorded in Decisions Made. Each decision is then recorded as a specmgr DEC based on the recommendation for that host run, naming the host run as context, with options, pros and cons, references in tag form to the TXT documents of REQ-008, and links to issues #1 to #4. Each DEC that replaces an old DEC carries forward, verbatim and with its source, the parts of the old DEC that the spike did not decide again, under `## More Information`. A carried-forward item whose premise no longer holds after the decision (for example sqlite-vec when SQLite is not chosen) is recorded there as an open question instead.
- REQ-005: Only after the owner has accepted the new DECs, the replaced DECs are marked superseded: DEC a6235507-22fa-4aed-a45e-d9707c0f13bd (storage layout) by the D3 DEC; DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 (derived state) fully, by the D2/D5 DEC and the D6 DEC together (still-valid parts such as SQLite rather than DuckDB, sqlite-vec for embeddings, type-level write locks and one shared core library are carried forward); DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef (change detection) by the D4 DEC (git-independent detection and stat before hash are carried forward; failure isolation becomes per line, with a shard that contains invalid lines read-only for the API until fixed, as decided by the owner in S7). The links go both ways in `## Related Artifacts` (`### Decisions`, `DEC <uuid>: <title>`) plus an `## Updates` entry in old and new DEC. DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b stays accepted with its body unchanged; an `## Updates` entry states that its driver "every node and edge its own file" is replaced by "one line per entity in sharded plain-text files", referencing the D3 DEC.
- REQ-006: The owner decides whether `spike/` is kept, archived or deleted after the DECs are accepted; the decision is recorded in Decisions Made and carried out. The raw data stays available through the git tag of REQ-008 in every case.
- REQ-007: The documents affected by the new DECs are listed (id or path, title, kind of change needed) in a follow-up GitHub issue and in this plan's `### More Information`: at least REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b (one commit per write), REQ 06f32855-c050-4fcd-8538-a3550ccff070 (full rebuild on start), REQ 41498f3b-3061-43d1-b910-44cc5d859409 (node folder layout), REQ d20e1a61-7dad-4978-812b-53f35287acf4 (failure isolation: adapt to per line with read-only shard), REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 (type-level lock), RSK 380eb6dc-eb38-4046-8884-14b4058d6410 (inode exhaustion), RSK 8401d706-a3dd-4205-9675-f73daec6d144 (cold start), the other affected REQ, UC, VCR, RSK and GOL documents, PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a, QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee, the `diagrams/` sources and renders, and AGENTS.md ("Accepted decisions" and "Planned architecture"). They are not changed here.
- REQ-008: Before any DEC is created, the comparison of REQ-002 and the three RESULTS.md reports of FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-3-spike-base (updated after any rerun) are stored as specmgr TXT documents, and the commit holding all raw results is tagged `spike-perf-results` and pushed; the TXT documents name the tag.
- REQ-009: A gap that matters for a decision is closed by a rerun with the owning feature's merged code, executed in this feature; its results go to the owning feature's results folder, the owning feature's RESULTS.md is updated, and the owning feature gets an `## Updates` entry. A gap caused by a defect in spike code is fixed by a pull request into `dev` against the owning feature's code before the rerun. A question that the measurements cannot answer is decided on non-performance grounds, and the DEC states the gap.

### Acceptance Criteria

- [ ] ACC-001: The completeness check of REQ-001 is part of the comparison; every gap is closed by a rerun (REQ-009, including the updated RESULTS.md and the owning feature's `## Updates` entry) or explained.
- [ ] ACC-002: The comparison contains everything REQ-002 requires, for all five host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`), all sizes, all three ratios and both shard widths.
- [ ] ACC-003: The comparison answers D1 to D5 and the feasibility question D6 per host run as required by REQ-003, and the owner has reviewed it.
- [ ] ACC-004: The owner's choice of the target host run is recorded; the DECs of REQ-004 exist in `docs/dec/`, are accepted by the owner, carry forward the still-valid parts under `## More Information`, state any unanswered gap, and pass `specmgr lint` and the specmgr `validate` tool.
- [ ] ACC-005: The superseded DECs carry the superseded status and the two-way links of REQ-005, set only after the new DECs were accepted; DEC 2c4a32c5 has its `## Updates` entry.
- [ ] ACC-006: The decision about `spike/` is recorded and carried out (REQ-006).
- [ ] ACC-007: The list of affected documents (REQ-007) is in a follow-up GitHub issue and in this plan's `### More Information`.
- [ ] ACC-008: The four TXT documents of REQ-008 exist, parse and name the tag `spike-perf-results`; the tag exists on GitHub before the first DEC is created.

### Scope

#### Included

- Consolidation, completeness check and comparison of all spike results; reruns to close gaps.
- One recommendation per question and host run (feasibility statement for D6); the owner's choice of the target host run.
- The TXT documents, the git tag, the DECs with carried-forward parts, the superseded status of the old DECs and the update of DEC 2c4a32c5.
- The decision about `spike/` and its execution.
- The list of documents that the new design affects.

#### Explicitly Out Of Scope

- New kinds of measurement (reruns of existing measurements are in scope, REQ-009).
- Updating REQ, UC, VCR, RSK, GOL, PRB, QA, diagrams and AGENTS.md to the new design (follow-up feature).
- The implementation of GraphMgr itself.

### Dependencies

#### Depends On

- FEAT feat-3-spike-base, Task 160.110: final pull request with `results/shared/RESULTS.md`, the measurement catalogue, the host runs, the thresholds and the expected-record matrix.
- FEAT feat-1-spike-cs, Task 160.110: `results/csharp/RESULTS.md` and its result records.
- FEAT feat-2-spike-py, Task 160.110: `results/python/RESULTS.md` and its result records.
- FEAT feat-5-spike-dgx2, Task 190.130: the `dgx2` results (C#, Python and M7) and the regenerated `results/csharp/RESULTS.md`, `results/python/RESULTS.md` and `results/shared/RESULTS.md` with the host run `dgx2`.

#### Blocks

- The follow-up feature that updates the specification documents to the new design.
- The start of the GraphMgr implementation.

### Design Notes

**Inputs:** the JSONL result records (format and checker defined in FEAT feat-3-spike-base), the three RESULTS.md reports and the environment files of the four hosts (nxt, jsys0, jsys1, dgx2; dgx2 from FEAT feat-5-spike-dgx2).

**Decision method (fixed before the results):** verdicts and margins are reported per host run, ratio, shard width, variant, library and D2 model. Each host run is its own deployment class (owner decision R6b, recorded in FEAT feat-3-spike-base). For every question and host run the comparison shows all variants and libraries side by side and gives one recommendation (for D6 a feasibility statement), weighing verdicts, margins and the non-performance criteria (REQ-003); no variant is pre-selected as representative of its language (owner decision R6a). D4 has no threshold of its own and is weighed on margins and qualitatively (S3). The owner then chooses the target host run, and the DECs follow the recommendation for that host run. Only the presentation (charts, depth of analysis) is refined after the results.

**Expected DECs:**

| Question | Expected DEC | Supersedes | Carried forward (under `## More Information`) |
|---|---|---|---|
| D1 | Implementation language | none | |
| D2, D5 | In-memory model and cold-start strategy (including the schema-validation library and policy) | DEC 4a3b078a, together with the D6 DEC | SQLite rather than DuckDB if SQLite is used; sqlite-vec for embeddings (open question if SQLite is not chosen); type-level write locks; one shared core library with thin REST and MCP layers |
| D3 | Storage layout: sharded JSONL, shard width, storage providers for attachments | DEC a6235507 | none |
| D4 | Change detection, including failure isolation per line with read-only shards (design decision S7, not measured) | DEC 3cccd4cb | git-independent detection; stat before hash |
| D6 | Git workflow: commits at stable states by the user, with measured limits | DEC 4a3b078a, together with the D2/D5 DEC (the "one git commit per API write" part) | none |

DEC 2c4a32c5 stays accepted with an `## Updates` entry (REQ-005). The storage-provider model and the "commit at stable states" workflow were agreed in the 2026-12-13 design discussion; they are recorded in these DECs as context, not re-decided.

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; stays accepted with an `## Updates` entry.
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; to be superseded.
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; to be superseded by the D2/D5 and D6 DECs together, with carried-forward parts.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; to be superseded with carried-forward parts.

### Task List

#### Phase 100: Preparation

- [ ] Task 100.100: Create branch `feat-4-spike-cmp` from `dev` after FEAT feat-1-spike-cs, FEAT feat-2-spike-py and the final pull request of FEAT feat-3-spike-base are merged.
- [ ] Task 100.110: Refine the presentation parts of this plan (charts, depth of analysis); record the changes as an `## Updates` entry and have the owner review them.

#### Phase 110: Consolidation

- [ ] Task 110.100: Consolidate and validate all result records and run the completeness check (REQ-001).
- [ ] Task 110.110: Close gaps that matter for a decision by fixes and reruns, and update the owning features' RESULTS.md (REQ-009).

#### Phase 120: Comparison

- [ ] Task 120.100: Write the comparison tables, the scaling and worker-count analysis, the combined read latency and staleness, and the M7 extrapolation (REQ-002).
- [ ] Task 120.110: Write the evidence, options, "not covered" items and one recommendation per question and host run, and the D6 feasibility statement (REQ-003).
- [ ] Task 120.120: Owner review of the comparison; record the outcome per question in Decisions Made.
- [ ] Task 120.130: Owner chooses the target host run; record it in Decisions Made (REQ-004).
- [ ] Task 120.140: Store the comparison and the three RESULTS.md reports as TXT documents; tag and push `spike-perf-results` (REQ-008).

#### Phase 130: Decisions

- [ ] Task 130.100: Create the DECs with the specmgr tools, carrying forward the still-valid parts under `## More Information` (REQ-004).
- [ ] Task 130.105: Owner acceptance of the DECs.
- [ ] Task 130.110: After acceptance, mark the superseded DECs with two-way links and add the `## Updates` entry to DEC 2c4a32c5 (REQ-005).

#### Phase 140: Close-Out

- [ ] Task 140.100: Owner decision about `spike/`; carry it out (REQ-006).
- [ ] Task 140.110: List the affected documents in this plan and open the follow-up GitHub issue (REQ-007).
- [ ] Task 140.120: Open a pull request into `dev` and merge after approval.

## Progress

### Current Status

**As of 2026-12-13**: Plan revised after the second refinement review and the owner decisions S1 to S10; ready for owner review. It starts after the other three spike features are merged.

### Blockers

- [ ] Owner review of this plan.
- [ ] Results of FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-3-spike-base.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-17 06:15:00.000+01:00 - Fifth host run `dgx2` (FEAT feat-5-spike-dgx2, Task 160.105)

Amended by FEAT feat-5-spike-dgx2, Task 160.105, with the owner's approval of 2026-12-17 (Decisions Made of 2026-12-17 06:15), as part of the shared pull request of that feature. REQ-002 and ACC-002 name five host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`). Depends On gains FEAT feat-5-spike-dgx2 (the `dgx2` results and the regenerated RESULTS.md, its Task 190.130). Reason: the shared pull request changes RM 13 (`spike/perf/README.md`), so the completeness check of REQ-001 expands over `dgx2`; RM and this plan change together. With a further owner approval of 2026-12-17, Design Notes "Inputs" name the environment files of the four hosts (nxt, jsys0, jsys1, dgx2; dgx2 from FEAT feat-5-spike-dgx2) instead of three. No other part of this plan was changed. Coordination: FEAT feat-5-spike-dgx2 Task 160.105 says to inform the session of this feature first, so that this file is not edited in parallel. No session of this feature was running (the feature has not started, Task 100.100 is open), so there was nobody to coordinate with.

#### 2026-12-13 12:58:00.000+01:00 - Revised after second refinement review

Applied S3 to S7 and the mechanical findings: three explicit D2 models with their inputs; D4 decided on margins; D5 per D2 model with M6c-o and T1 at 10 changed shards; D6 reclassified as a feasibility check; failure isolation per line with read-only shards for the D4 DEC; carried-forward parts under `## More Information`, conditional items as open questions; owner acceptance (Task 130.105) before supersession (Task 130.110, formerly after Task 130.120, which is removed); consistent "fully, by the D2/D5 and D6 DECs together"; extra and conditional runs included as information; reruns update the owning RESULTS.md, defects fixed by pull request; list of affected documents extended and moved out of the frozen comparison; acceptance criteria for all parts of REQ-008 and REQ-009; issues cited as links; exact tasks in Depends On; more "not covered" items.

#### 2026-12-13 12:33:00.000+01:00 - Revised after refinement review

Applied the owner decisions R6 to R8 and the mechanical findings of the first refinement review.

#### 2026-12-13 12:00:00.000+01:00 - Created

Plan drafted from the 2026-12-13 planning session (decision 8: create the comparison feature now). GitHub issue #4 created.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-17 06:15:00.000+01:00 - Host run `dgx2` added (owner approval)

The owner approved on 2026-12-17 (relayed by the orchestrator of FEAT feat-5-spike-dgx2) the amendment of this plan for the fifth host run `dgx2`, as decided in G3 of FEAT feat-5-spike-dgx2 (owner decision of 2026-12-16): REQ-002 and ACC-002 name five host runs, and Depends On gains FEAT feat-5-spike-dgx2. `dgx2` is an aarch64 host (NVIDIA GB10); each host run stays its own deployment class (R6b), so `dgx2` gets its own recommendations like the other four host runs.

#### 2026-12-13 12:58:00.000+01:00 - Questions refined before the results

Per owner decisions S3 to S7 (recorded in FEAT feat-3-spike-base): D4 is weighed without its own threshold; D2 has three models, the hybrid judged by sums of measured parts; D5 is answered per D2 model, including objects loaded from the SQLite cache; D6 is a feasibility check of the agreed workflow; failure isolation per line with read-only shards is a design decision recorded in the D4 DEC.

#### 2026-12-13 12:33:00.000+01:00 - Decision method, results location and supersession

Per owner decisions R6 to R8 (recorded in FEAT feat-3-spike-base, together with the planning decisions 1 to 8): all variants are shown side by side and each host run is its own deployment class with its own recommendation; the owner chooses the target host run; the results become TXT documents with a git tag before any DEC is written; the new DECs fully supersede the old ones and carry forward the still-valid parts, while DEC 2c4a32c5 stays with a clarifying update.

#### 2026-12-13 12:00:00.000+01:00 - Created before the results exist

The owner decided to create this feature together with the others, so that the shared result format and thresholds can be checked against what the comparison needs.

### Related PRs / Commits

- [Issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4): tracking issue for this feature.
- [Issue #1](https://github.com/dfch/biz.dfch.GraphMgr/issues/1), [Issue #2](https://github.com/dfch/biz.dfch.GraphMgr/issues/2), [Issue #3](https://github.com/dfch/biz.dfch.GraphMgr/issues/3): the spike features this one consolidates.

### More Information

The design discussion of 2026-12-13 that led to the redesign covers: two components (node-edge manager and storage providers), sharded JSONL with 3-character shards, in-memory runtime model, check-before-read change detection, and commits at stable states. It is summarized in FEAT feat-3-spike-base and is recorded in the DECs of this feature. The list of affected documents (REQ-007) is added here in Task 140.110.
