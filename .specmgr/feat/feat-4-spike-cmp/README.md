---
classification: null
created: '2026-12-13T11:59:45.189+01:00'
id: feat-4-spike-cmp
status: planning
type: feat
updated: '2026-12-22T18:54:52.102+01:00'
version: 1.0.0
---

# Feature: Perf Spike: Comparison and Decisions

## Plan

### Overview

The GraphMgr storage redesign (sharded JSONL, graph held in memory, shard rewrite per write, git commits at stable states made by the user, attachments in separate storage providers) leaves six questions open. The performance spike measures them: FEAT feat-3-spike-base (issue #3) provides the shared base and the git benchmark, FEAT feat-1-spike-cs (issue #1) the C# measurements, FEAT feat-2-spike-py (issue #2) the Python measurements, and FEAT feat-5-spike-dgx2 the fifth host run `dgx2` (C#, Python and M7). This feature consolidates all results, gives one recommendation per decision and host run, has the owner decide each question (with all five host runs as reference classes; owner decision of 2026-12-20: no single target host run), and records the decisions as specmgr DECs.

The questions and the measurements that answer them:

- D1: implementation language (C# / .NET 10 vs Python 3.14): all language measurements, plus the non-performance criteria.
- D2: in-memory model, with three options: (a) objects only (M1, M2, M3, M5), (b) hybrid, objects plus a SQLite index, `:memory:` or file (sums of M1 + M6 build, M2 + M6 memory, M3 + M6w row update; queries from the faster of M5 and M6), (c) SQLite only, `:memory:` or file (M6d, M6w; queries from M6, whose database has the same content).
- D3: shard width (2 vs 3 hex characters): M1, M1b, M3, M4, M4b, M4c, M6d, M6w, M6c, M6c-o at both widths; M7 at both widths for s1m; M5 and M6 do not depend on shard width, and their 3-character results stand for both widths.
- D4: change detection (stat check before every read vs throttled check plus watcher): M4 part (s), M4b, M4c, combined with M5 read latency; decided on margins and qualitatively, without a threshold of its own (owner decision S3).
- D5: cold start (full rebuild on every start vs incremental cache), per D2 model, including the schema-validation library: M1 and M1b vs M6c (SQLite models) and M6c-o (objects loaded from the SQLite cache), with T1 for the cache options judged at 10 changed shards.
- D6: feasibility of the agreed git workflow (commits at stable states by the user) at 1M and 12M entities: M7 with T7; answered as feasible, feasible with limits, or not feasible, per host run (owner decision S6).

### Requirements

- REQ-001: All result records of FEAT feat-1-spike-cs, FEAT feat-2-spike-py, FEAT feat-3-spike-base and FEAT feat-5-spike-dgx2 are consolidated, validated with the result checker of FEAT feat-3-spike-base, and checked for completeness against the expected-record matrix (RM 13) in `spike/perf/README.md`. The completeness check uses `spike/perf/dotnet/batches/check_matrix.py` and `spike/perf/python/batches/check_matrix.py` for the language rows and `.specmgr/feat/feat-5-spike-dgx2/check_m7_shared.py` for the shared M7 rows, or a feat-4 tool that covers all three if these do not suffice; the tools used are named in the comparison. Every missing, stopped, skipped or failed value is listed with its reason. Records outside the matrix (for example M6d `sqlite-file` cold `file_size`) are not counted for completeness and are listed for information. Before any rerun, the different grouping of M2 for the newest-batch rule of RM 12.1 (`make_results.py` treats M2 as its own configuration, `check_matrix.py` folds it into M1; FEAT feat-2-spike-py unapplied review finding D4) is resolved or its effect on the rerun is stated.
- REQ-002: A specmgr TXT document "Perf Spike: Comparison" presents, per host run (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`; `dgx2` is delivered by FEAT feat-5-spike-dgx2), all variants and libraries of both languages side by side, including the extra and conditional runs (`par-sgc`, `cpython-st-slots`, `cpython-st-json`) with their verdicts, with no representative chosen per language: M1, M1b, M2, M3, M4, M4b, M4c, M5, M6, M6d, M6w, M6c and M6c-o per language, variant and library; M7 per host run, ratio and shard width; across the dimensions size, ratio and shard width as far as RM 13 measures them; with the threshold verdicts T1 to T7 and their margins for the three D2 models, the scaling over the sizes, and the effect of the worker count (`nxt` vs `nxt-w8`). For M3 it shows p50 next to p99 at both shard widths, computed from the records for every host run including `dgx2`; p50 is context only, and T3 stays judged on p99 (RM 14). For D4 it reports the combined latency of a read and the check that guards it, and the staleness of the watcher option; for D6 it states the change volume per stable state that the assessment assumes and extrapolates M7 to it, and states the margin of the T7 verdicts. A section "Comparability and measurement caveats" consolidates at least:
  - the differences between the SQLite versions of the two languages, or that there are none;
  - the Python timing caveats of `results/python/RESULTS.md` section 8 and TXT e552cecc-c71f-431c-b577-4a76514a48a0 section 2 (M1b `t1` includes schema preparation and the fixture check; `cpython-pp` worker imports fall inside `load_phase` and `t1`; M6 behind T1 (b) runs with GC on, M6d behind T1 (c) with GC off; `executemany()` per shard slice in Python vs one insert per row in C# and `check_sql.py`; the GC policy; pool start-up inside the timings; the different M6w `old` check);
  - the unfixed C# review findings of `results/csharp/RESULTS.md` section 9 (among them M6c and M6c-o not checking the `new` values after ready, and no row-count check after reconcile) and whether each one affects a verdict;
  - memory: the T2 (b) hybrid values are upper bounds, not exact sums (`sqlite-file` `rss_delta` far above `cache_size`); T2 of `cpython-pp` rests on a sampled PSS peak, sampled differently on `dgx2` (accepted deviation ACC-004 of FEAT feat-5-spike-dgx2); the per-entity M2 figures and the highest s12m PSS peak against the T2 limit are part of the D1 and D2 evidence;
  - warm M6c and M6c-o values affected by issue #11 (launcher cache copy), marked as suspect;
  - background load per host run from `params.machine_load` and the run conditions (`nxt` and `nxt-w8` ran at different times under owner load, TSK f4c94fce-f68e-46e3-b7c6-896239a76ef0 R6 overridden; `jsys0` has other users; `jsys1` is a VM; `dgx2` has unpinned cores of two kinds), and the limit this sets on the worker-count analysis.
- REQ-003: For each question D1 to D5 and each host run, the comparison states the evidence (measurements, verdicts, margins), the non-performance criteria that apply, the options with pros and cons, what the spike did not cover, and one recommendation per host run; for D6 it states, per host run, whether the agreed workflow is feasible, feasible with limits (naming them) or not feasible, and names possible follow-ups for a negative result without deciding them. Each host run is its own deployment class; there is no overall verdict across host runs. Extra and conditional variants (for example server GC `par-sgc`) may be recommended as a deployment setting of their language, labelled as such. The non-performance criteria for D1 are at least: library ecosystem (MCP SDK, REST framework, embeddings, JSON Schema, SQLite), availability of 3.14t wheels, libraries that failed the fixture check, fit with SpecMgr and the current toolchain (Python, uv), maintainability, deployment, and the owner's preference. For D5, validation cost is weighed without a threshold, and a validation policy (for example only on write and for changed shards) may be proposed. A result whose cause is not established but which decides a verdict (the M3 p99 tail at shard width 2, cause left open by owner decision of 2026-12-18) is reported as an unexplained finding; the recommendation states how far it rests on it, and a diagnostic follow-up may be named but is not run here (new kind of measurement). "Not covered" lists at least: for D3, git cost at 2-character shards for s12m, and that the stat sweep over all shards (T6) splits by shard width in both languages; for D4, network filesystems and polling (a driver of DEC 3cccd4cb; the spike runs on local ext4 only); for D5, a binary object snapshot; for D6, M7 `gc` measured at s1m only (RM 15); for all, embeddings, storage providers, attachments, and the background load limits of REQ-002.
- REQ-004: After owner review, the owner decides each question and which host runs the decisions are based on; the decisions are recorded in Decisions Made. Amended by owner decision of 2026-12-20 (formerly "the owner chooses the target host run"): there is no single target host run; GraphMgr may run on all five measured host runs and on other systems, and all five host runs are reference classes. Each decision is then recorded as a specmgr DEC based on the owner's decision, stating that it holds on all five host runs and quoting the range over the host runs and, where relevant, the weakest host run with its reason, with options, pros and cons, references in tag form to the TXT documents of REQ-008, and links to issues #1 to #4. The decision method (per host run, no overall verdict across host runs) is unchanged. Each DEC that replaces an old DEC carries forward, verbatim and with its source, the parts of the old DEC that the spike did not decide again, under `## More Information`. A carried-forward item whose premise no longer holds after the decision (for example sqlite-vec when SQLite is not chosen) is recorded there as an open question instead.
- REQ-005: Only after the owner has accepted the new DECs, the replaced DECs are marked superseded: DEC a6235507-22fa-4aed-a45e-d9707c0f13bd (storage layout) by the D3 DEC; DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 (derived state) fully, by the D2/D5 DEC and the D6 DEC together (still-valid parts such as SQLite rather than DuckDB, sqlite-vec for embeddings, type-level write locks and one shared core library are carried forward); DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef (change detection) by the D4 DEC (git-independent detection and stat before hash are carried forward; failure isolation becomes per line, with a shard that contains invalid lines read-only for the API until fixed, as decided by the owner in S7). The links go both ways in `## Related Artifacts` (`### Decisions`, `DEC <uuid>: <title>`) plus an `## Updates` entry in old and new DEC. DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b stays accepted with its body unchanged; an `## Updates` entry states that its driver "every node and edge its own file" is replaced by "one line per entity in sharded plain-text files", referencing the D3 DEC.
- REQ-006: Before the tag of REQ-008 is created, the owner decides for the raw data outside git (the launcher job logs of FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-5-spike-dgx2, the smoke and probe tarball removed under TSK f4c94fce R4, and the local logs that hold the C# `FileSystemWatcher` event counts) whether it is kept with the tag or dropped knowingly; the decision is recorded in Decisions Made and carried out. Amended by owner decision of 2026-12-20: it is kept, as raw files (not a tarball) on the orphan branch `archive/spike-perf-raw` with a README that names the tag `spike-perf-results`, its commit and the contents of each folder; the branch is pushed only after a read-only inventory of the hosts `jsys0`, `jsys1` and `dgx2`, a scan for sensitive content (user names, home paths, internal addresses, tokens) and the owner's OK. After the DECs are accepted, the owner decides whether `spike/` is kept, archived or deleted, and what happens to the spike data, toolchains, virtual environments and caches on the hosts `nxt`, `jsys0`, `jsys1` and `dgx2` (including `tmp/` on nxt); the decisions are recorded in Decisions Made and carried out. If `spike/` is archived or deleted, the pointers to it in AGENTS.md ("Spike") are changed to the tag in the same pull request; no other AGENTS.md change is made here. The git-tracked raw data stays available through the git tag of REQ-008 in every case.
- REQ-007: The documents affected by the new DECs that stay out of scope here are listed (id or path, title, kind of change needed) in a follow-up GitHub issue and in this plan's `### More Information`: at least the affected UC and GOL documents, PRB e1dd6083-cbd6-42da-a285-bf9e80c21d5a, QA 797b22c3-dd5d-4a66-ac74-64a1f1ce36ee, the `diagrams/` sources and renders, and AGENTS.md ("Accepted decisions", "Planned architecture", the DEC file-naming statement under "docs/" (the specmgr tool names new DEC files `<uuid>-<slug>.md` without the `dec-` prefix; owner decision of 2026-12-21: to be revisited) and, unless changed under REQ-006, "Spike"). The list also states the outcome of REQ-010 to REQ-012 (REQs kept, changed, rejected or superseded and new; VCRs deleted, changed and new; RSKs updated) and any UC, GOL, PRB, QA or diagram change that the walkthrough identifies but leaves out of scope. These documents are not changed here. Amended by owner decision of 2026-12-21: the REQ, VCR and RSK documents (among them REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b, REQ 06f32855-c050-4fcd-8538-a3550ccff070, REQ 41498f3b-3061-43d1-b910-44cc5d859409, REQ d20e1a61-7dad-4978-812b-53f35287acf4, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ fd11706d, REQ 4d76e656, REQ 0acf8b18, REQ 2fdb2f37, REQ cbad3818, RSK 380eb6dc-eb38-4046-8884-14b4058d6410, RSK 8401d706-a3dd-4205-9675-f73daec6d144, RSK 861a5931 and RSK 6342b261) are updated in this feature under REQ-010 to REQ-012. Amended by owner decision of 2026-12-22: GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde (Keep Graph Data Precisely Trackable in Version Control) is rewritten in this feature (Phase 135) and is removed from the list of out-of-scope documents; the other affected GOLs stay on it.
- REQ-008: Before any DEC is created, the comparison of REQ-002 and the three RESULTS.md reports (`results/shared/RESULTS.md` of FEAT feat-3-spike-base, `results/csharp/RESULTS.md` of FEAT feat-1-spike-cs and `results/python/RESULTS.md` of FEAT feat-2-spike-py, the latter two co-authored by FEAT feat-5-spike-dgx2 for `dgx2`; all updated after any rerun) are stored as specmgr TXT documents, and the commit holding all raw results is tagged `spike-perf-results` and pushed; the TXT documents name the tag.
- REQ-009: A gap that matters for a decision is closed by a rerun, executed in this feature. A rerun follows the rules R1 to R10 of TSK f4c94fce (C# first, a single orchestrator with `--lock-wait 0`, batch split at configuration boundaries, cache deletion, newest-batch rule, hash checks). Its results go to the owning feature's results folder (`dgx2` cells: `results/<lang>/dgx2/`, owned by FEAT feat-5-spike-dgx2), the RESULTS.md that holds the cell is regenerated, and the owning feature gets an `## Updates` entry (for `dgx2` cells FEAT feat-5-spike-dgx2, plus FEAT feat-1-spike-cs or FEAT feat-2-spike-py as co-owner of the report). A gap caused by a defect in spike code is fixed by a pull request into `dev` against the owning feature's code before the rerun; the new `bench_commit` is then added to the commit descriptions of the report generators (for example `BENCH_DIFF` in `spike/perf/dotnet/results_report.py`) and to the RESULTS.md known-limitations section, so the report does not call it unrecorded. Before the first rerun, the owner decides whether the shared-script fixes of issue #17 (for example `hashes --record` writing PASS and exiting 1) must land first. A question that the measurements cannot answer is decided on non-performance grounds, and the DEC states the gap.
- REQ-010: (Added by owner decision of 2026-12-21.) Each REQ in `docs/req/` is reviewed with the owner, one at a time, against the accepted DECs, and is kept, changed, or rejected/superseded; new REQs are created where a DEC needs one. For each REQ the outcome, its reason and the deciding DEC are recorded in the REQ (`## Updates`, and the REQ's notes where it is changed) and in Decisions Made. Amended on 2026-12-21: the REQ format has no `## Updates` section, so the record is a `## Notes` entry in every REQ. The changes are made with the specmgr tools; REQ `## Level` stays `SRS`, and obligation is expressed in the statement wording ("shall").
- REQ-011: (Added by owner decision of 2026-12-21.) The VCRs follow the REQ outcomes of REQ-010: a VCR whose REQ is rejected or superseded is deleted; a VCR whose REQ changes is updated; a new REQ gets a new VCR. Acceptance criteria take the spike thresholds (RM 14, T1 to T7) and the figures of the comparison TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d where applicable. Afterwards every VCR verifies an existing, non-rejected REQ or UC.
- REQ-012: (Added by owner decision of 2026-12-21.) Each RSK in `docs/rsk/` is reviewed with the owner, and its residual assessment, strategy, mitigation and status are updated from the accepted DECs and the spike figures, citing them (DEC ids, and the comparison TXT with its section). Amended by owner decision of 2026-12-22: RSK 8401d706-a3dd-4205-9675-f73daec6d144 is split; it is refocused on the full rebuild and closed, and the cold-start cost of re-embedding is the new RSK 37596920-945b-46e1-a92b-6dad019d6c15 (open), so five RSKs are in scope.

### Acceptance Criteria

- [ ] ACC-001: The completeness check of REQ-001 is part of the comparison and names its tools; every gap is closed by a rerun (REQ-009, including the regenerated RESULTS.md and the owning feature's `## Updates` entry) or explained; the decisions on issue #11 and issue #17 are recorded in Decisions Made.
- [ ] ACC-002: The comparison contains everything REQ-002 requires, for all five host runs (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`), every cell of the RM 13 matrix and every RM 14 verdict, including the caveats section.
- [x] ACC-003: The comparison answers D1 to D5 and the feasibility question D6 per host run as required by REQ-003, and the owner has reviewed it. Met: owner review item by item on 2026-12-20 (Decisions Made of 2026-12-20 16:50 and 17:09).
- [x] ACC-004: The owner's decision on the host runs is recorded (amended by owner decision of 2026-12-20: no single target host run, all five host runs as reference classes); the DECs of REQ-004 exist in `docs/dec/`, state that each decision holds on all five host runs with the range over them and, where relevant, the weakest host run with its reason, are accepted by the owner, carry forward the still-valid parts under `## More Information`, state any unanswered gap, and pass `specmgr lint` and the specmgr `validate` tool. Met on 2026-12-21: the five DECs accepted by the owner (Task 130.105), lint and validate pass (Updates of 2026-12-21 09:50).
- [x] ACC-005: The superseded DECs carry the superseded status and the two-way links of REQ-005, set only after the new DECs were accepted; DEC 2c4a32c5 has its `## Updates` entry. Met on 2026-12-21 (Task 130.110, Updates of 2026-12-21 09:50).
- [ ] ACC-006: The decisions about the raw data outside git, `spike/` and the host data are recorded and carried out (REQ-006); AGENTS.md does not point to missing files.
- [ ] ACC-007: The list of affected documents (REQ-007) is in a follow-up GitHub issue and in this plan's `### More Information`.
- [x] ACC-008: The four TXT documents of REQ-008 (the comparison and the three RESULTS.md reports) exist, parse and name the tag `spike-perf-results`; the tag exists on GitHub before the first DEC is created. Met on 2026-12-20: TXTs 477c41a8, b24ac8ee, ee74c211, 42b34b6b; tag on 83f1e28b pushed before any DEC (Updates of 2026-12-20 21:47).
- [x] ACC-009: Every REQ in `docs/req/` has been reviewed with the owner and has a recorded outcome (kept, changed, or rejected/superseded) with its reason and deciding DEC, in the REQ's `## Updates` (amended: `## Notes`, REQ-010) and in Decisions Made; changed and new REQs pass `specmgr lint` (REQ-010). Met on 2026-12-21: all 20 REQs reviewed, outcomes in each REQ's `## Notes` and in Decisions Made of 2026-12-21 15:58; lint passes on all 36 REQs (Updates of 2026-12-21 15:58).
- [x] ACC-010: The VCR set is consistent with the REQ outcomes: no VCR remains for a rejected or superseded REQ, the VCRs of changed REQs are updated, each new REQ has a VCR, every VCR verifies an existing, non-rejected REQ or UC, and `specmgr lint` passes on all VCRs (REQ-011). Met on 2026-12-22: 21 VCRs, each verifying a non-superseded REQ; lint passes on all VCRs (Updates of 2026-12-22 18:52).
- [ ] ACC-011: All five RSKs (amended by owner decision of 2026-12-22, formerly "all four": the four existing RSKs, among them the refocused RSK 8401d706-a3dd-4205-9675-f73daec6d144, plus the new RSK 37596920-945b-46e1-a92b-6dad019d6c15) have an updated residual assessment, strategy, mitigation and status that cite the DECs and the spike figures, and `specmgr lint` passes on them (REQ-012).

### Scope

#### Included

- Consolidation, completeness check and comparison of all spike results; reruns to close gaps.
- One recommendation per question and host run (feasibility statement for D6); the owner's decisions per question, with all five host runs as reference classes (owner decision of 2026-12-20: no single target host run), and sizing guidance derived from the measurements.
- The TXT documents, the git tag, the DECs with carried-forward parts, the superseded status of the old DECs and the update of DEC 2c4a32c5.
- The decisions about the raw data outside git, `spike/` and the host data, and their execution, including the AGENTS.md pointer change of REQ-006.
- The list of documents that the new design affects and that stay out of scope here (REQ-007).
- Updating the REQ, VCR and RSK documents to the new design: the REQ walkthrough with the owner, the VCR changes that follow from it, and the RSK updates (REQ-010 to REQ-012, Phase 135; owner decision of 2026-12-21).
- Rewriting GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde (Keep Graph Data Precisely Trackable in Version Control) to the new design (Phase 135; owner decision of 2026-12-22, scope widened to this one GOL).
- Closing the spike coordination documents (TSK f4c94fce, TXT e552cecc, issue #4).

#### Explicitly Out Of Scope

- New kinds of measurement, including diagnostic runs for unexplained results (reruns of existing measurements are in scope, REQ-009).
- Updating UC, GOL, PRB, QA, diagrams and AGENTS.md to the new design (listed under REQ-007 for follow-up work), unless the owner decides otherwise during the walkthrough of Phase 135; the only AGENTS.md change here is the pointer change of REQ-006. Amended by owner decision of 2026-12-21: REQ, VCR and RSK moved to Included. Amended by owner decision of 2026-12-22: GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde moved to Included; all other GOLs stay out of scope.
- The implementation of GraphMgr itself.

### Dependencies

#### Depends On

- FEAT feat-3-spike-base, Task 160.110: final pull request with `results/shared/RESULTS.md`, the measurement catalogue, the host runs, the thresholds and the expected-record matrix.
- FEAT feat-1-spike-cs, Task 160.110: `results/csharp/RESULTS.md` and its result records.
- FEAT feat-2-spike-py, Task 160.110: `results/python/RESULTS.md` and its result records.
- FEAT feat-5-spike-dgx2, Task 190.130: the `dgx2` results (C#, Python and M7) and the regenerated `results/csharp/RESULTS.md`, `results/python/RESULTS.md` and `results/shared/RESULTS.md` with the host run `dgx2`.
- TXT e552cecc-c71f-431c-b577-4a76514a48a0: handoff from FEAT feat-2-spike-py (p50/p99 of M3 at width 2, Python timing and memory caveats, data outside git).

#### Blocks

- The follow-up work on the documents that stay out of scope here (UC, GOL, PRB, QA, diagrams, AGENTS.md; REQ-007). Amended by owner decision of 2026-12-21: the REQ, VCR and RSK updates are done in this feature (Phase 135), not in a follow-up feature.
- The start of the GraphMgr implementation.

### Design Notes

**Inputs:**

- the JSONL result records (format and checker defined in FEAT feat-3-spike-base), the three RESULTS.md reports (shared, csharp, python; the csharp and python reports include `dgx2`) and the environment files of the four hosts (nxt, jsys0, jsys1, dgx2; dgx2 from FEAT feat-5-spike-dgx2);
- the hash-check records `results/{csharp,python}/hash-check-final.json` and `hash-check-final-dgx2.json`, `results/shared/hash-check-final.json`, `results/shared/hashes/` and `results/shared/datasets.json`, and `results/shared/report-notes.json`;
- the Decisions Made and review findings (applied and not applied) of FEAT feat-1-spike-cs, FEAT feat-2-spike-py (including quick summaries (a) and (b)), FEAT feat-3-spike-base and FEAT feat-5-spike-dgx2 (including the Phase 195 corrections, which replace figures sent to the owner earlier);
- TXT e552cecc-c71f-431c-b577-4a76514a48a0 (handoff; its section 6 speaks of four RESULTS.md files, there are three);
- issue #11 (launcher cache copy; warm M6c slower than cold) and issue #17 (shared-script follow-ups from the FEAT feat-5-spike-dgx2 review).

**Decision method (fixed before the results):** verdicts and margins are reported per host run, ratio, shard width, variant, library and D2 model. Each host run is its own deployment class (owner decision R6b, recorded in FEAT feat-3-spike-base). For every question and host run the comparison shows all variants and libraries side by side and gives one recommendation (for D6 a feasibility statement), weighing verdicts, margins and the non-performance criteria (REQ-003); no variant is pre-selected as representative of its language (owner decision R6a). D4 has no threshold of its own and is weighed on margins and qualitatively (S3). The owner then decides each question, and the DECs follow the owner's decisions. Amended by owner decision of 2026-12-20: instead of choosing one target host run, the owner treats all five host runs as reference classes, and each DEC states that its decision holds on all five, with the range over the host runs and, where relevant, the weakest host run with its reason; the method above (per host run, no overall verdict across host runs) is unchanged. Only the presentation (charts, depth of analysis) and the added context (p50 next to p99, the caveats section) are refined after the results; the verdicts and thresholds are not changed.

**Comparison layout (Task 100.110; presentation and added context only, under the decision method above):**

- Generation: a feat-4 script, `.specmgr/feat/feat-4-spike-cmp/make_comparison.py`, generates every table of the comparison from the records. It uses the standard library only, like the report generators, and follows the newest-batch rule of RM 12.1 after Task 110.110. The prose is written by hand; it takes its numbers from these tables or names the section of a RESULTS TXT that holds them.
- Table cells: each cell shows the median over the runs (RM 14), formatted as in the RESULTS reports. Minimum and maximum are not repeated; the RESULTS TXTs hold them, and each table names the section. A judged cell is marked as borderline (`~`) when its run minimum or maximum lies on the other side of the limit from its median; the verdict stays that of the median.
- Charts: none; the comparison uses tables only. A specmgr TXT is markdown and holds no images, and every number must be readable and checkable in the TXT. Scaling and the worker count are shown as factor tables, not as curves. If the owner asks for charts at the review (Task 120.120), the same script makes them as specmgr SVG documents, referenced by tag from the TXT. A chart never carries a number that is not also in a table.
- Top-level sections, in this order:
  1. Summary: one table per host run with one row per question D1 to D6. Each row gives the recommendation (D6: the feasibility), the main evidence in one line, and the unexplained findings it rests on. After the owner review of 2026-12-20 the rows give the owner's decision per host run instead (the recommendations stay in section 6), and a subsection lists how the open owner inputs were resolved.
  2. Sources and completeness (REQ-001): the tag and the `bench_commit` values, the tools run with their result, and a gap table (host run, language, measurement, cell, status, reason, closed by a rerun or explained). It also lists the records outside the matrix (information) and the decisions of Task 110.105.
  3. Verdicts (RM 14):
     - Overview: per threshold and D2 model, one row per variant or composite of both languages (C# first, then Python; extra and conditional runs labelled). The columns are host run × width, with one table per size (deviation from one table with host run × size × width columns, accepted by the owner on 2026-12-20), and each cell holds the pass and fail counts over the ratios and the worst value / limit.
     - Detail: one table per threshold, model and host run. The rows are size (s1m, s12m) × ratio × width and the columns are all variants of both languages. Each cell holds `verdict value (margin; value/limit)`, as in the RESULTS reports. Hybrid tables are labelled as approximations. T7 uses the same form, with its two parts.
  4. Measurements (every RM 13 cell): one table per measurement (M1 to M7) and host run.
     - Rows are size (all four sizes) × ratio × width. Columns are all variants and libraries of both languages side by side, with a language prefix (`cs st`, `py cpython-st`). Extra and conditional runs are labelled columns, and a cell outside the matrix shows `-`.
     - Series (cache, `fsync`, `kind`, `query`, `changes`) are column groups. A table that would have more than 12 value columns is split by series.
     - M3 shows p50 next to p99 at both widths for every host run.
     - Each table holds the main metric of its measurement. The other required metrics (phases, `visited_sum`, counts) follow in a second table for the same measurement.
  5. Cross-cutting analysis:
     - Scaling: factor tables (s100k / s10k, s1m / s100k and s12m / s1m, set against the entity factor) per measurement and variant, at ratio 5 and width 3, for every host run.
     - Worker count: `nxt-w8` / `nxt` factor tables, with `load1` and the run times next to them, labelled with the limit that the background-load caveat sets.
     - D4: the combined latency, given as sums of p50 and of p99 of M4 `stat_sweep` and M5 `query` neighbours and labelled as an approximation (sums of separately measured parts). It also gives the watcher staleness as M4c `notify` and `notify_reload` p50 / p99.
     - D6: the measured points of 1, 100 and 10 000 changes and, per configuration, the change volume at which each T7 time is reached and the worst case (every shard changed), from a shard-saturation model (amended by the owner review of 2026-12-20; it replaces the linear interpolation of the draft): the M7 changes are uniform over all entities without replacement, so the git cost follows the expected number of changed shards per kind, `S * (1 - exp(-n_k / S))`, fitted per host run, size, ratio and width through the points at 1 and 10 000 changes and checked against the point at 100 changes. No change volume is assumed (owner decision); the results are labelled inferred, information and not a verdict; a volume beyond 10 000 changes is labelled as an extrapolation.
     - Expected performance and hardware requirements (section 5.5, added by the owner decision of 2026-12-20 on Task 120.130): sizing guidance derived from the measurements and labelled inferred (memory per entity and per size with and without the SQL index, CPU and workers for start-up, filesystem, git limits per host run, what hurts), with the caution that systems unlike the five host runs are an extrapolation.
  6. Questions D1 to D6, each with the same subsections:
     - question and options;
     - evidence per host run: the verdicts and margins that matter, with pointers to sections 3 to 5;
     - non-performance criteria (D1: the list of REQ-003);
     - options with pros and cons, as a table;
     - unexplained findings, and how far the recommendation rests on them;
     - not covered;
     - recommendation per host run, as a table: host run, recommendation or feasibility, main reason, and whether it rests on an unexplained finding (yes or no). Extra variants are labelled as deployment settings.
     - owner decision (added after the owner review of 2026-12-20): the owner's decision with its evidence, range over the host runs and the weakest host run; the recommendation and evidence above it stay unchanged.
  7. Comparability and measurement caveats (REQ-002).
  8. Not covered, for all questions.
  9. Sources: the record files, the generator commits, the hash-check records and the environment files.
- Depth of analysis:
  - D1 and D2: full depth (all variants, libraries, D2 models and host runs).
  - D3: the measurements that depend on the shard width, and M7.
  - D4: margins and qualitative weighing, without a threshold (S3).
  - D5: per D2 model, with the validation cost per library weighed without a threshold.
  - D6: short (T7 verdicts, margins, extrapolation, limits).
  - Every statement of a cause is labelled as inferred or as a hypothesis, as in section 6 of the RESULTS reports. Nothing is measured anew.
- Unexplained findings: each question that an unexplained finding affects holds it in a register, with the cells and verdicts that the finding decides. The registers hold at least:
  - the M3 p99 tail at width 2 (REQ-003; TXT e552cecc section 1, Python RESULTS 6.6, C# RESULTS 6.7);
  - the C# M6 neighbours p99 tail at s1m, ratio 5, width 3 on `jsys1` and `dgx2`, which decides T4 (c) at s1m there (C# RESULTS 6.10);
  - the M6 neighbours p99 at s12m, ratio 10, which fails T4 (c) on every host run in both languages (C# RESULTS 6.8, Python RESULTS 6.12);
  - the warm M6c anomaly (issue #11; C# RESULTS 6.9);
  - U5, the C# reload of one shard much slower than Python's at s12m (M4b, M4c `notify_reload`; C# RESULTS 3.8, Python RESULTS 3.14), which decides no verdict but bounds the staleness of D4 option B in C# (added by the owner review of 2026-12-20).
- Not in the register (owner decision of 2026-12-20): Python's T4 and T5 fails at ratio 10, a steady cost difference (inferred).
- Caveats section:
  - Contents: one subsection for each REQ-002 item. Further items from the RESULTS reports follow: the cold page cache of the VM `jsys1`; the per-job memory limit on `nxt`, which varied with the owner's work; the git builds and zlib versions, which differ per host; the point at which M7 reads `machine_load`; `dgx2` as a dedicated host; five runs per cell (three at s12m) without further statistics; and the synthetic data.
  - Form: each item states what it is, its source (RESULTS section, TXT or plan), the affected measurements and cells, whether it affects a verdict (and which), and how the recommendation handles it. The unfixed C# review findings are a table: finding, effect, affected verdicts.
- Not covered: each question lists its own items in its section: the items of REQ-003 and what the results add. The items that apply to all questions (embeddings, storage providers, attachments, the background-load limits) are listed once, in section 8, and each question refers to them. Each item states what is not covered, why (out of scope, RM 15 or design), the consequence for the recommendation, and a possible follow-up, named but not decided.
- Size and split: the comparison is one TXT.
  - Size: an estimate from the reports is about 270 KB for the measurement tables with medians only and about 230 KB for the verdict detail. A test TXT of 924 KB (both language reports in one body) passed `specmgr lint` in about 6 s, so size alone does not force a split.
  - Fallback: if the specmgr tools cannot store the TXT (Task 120.140), it is split at section 4, and the measurement tables go into appendix TXTs that name the main TXT and the tag. This would change the number of TXT documents in REQ-008 and ACC-008, so it needs the owner's approval first.

**Expected DECs:**

| Question | Expected DEC | Supersedes | Carried forward (under `## More Information`) |
|---|---|---|---|
| D1 | Implementation language (owner decision of 2026-12-20: C# / .NET 10) | none | nothing carried forward; the consequences are recorded as open questions: a second toolchain (.NET SDK) next to uv, with the repository scaffold (Python, uv) replaced in the follow-up feature; embeddings through ONNX Runtime or a Python sidecar (open question for the embedding design) |
| D2, D5 | In-memory model and cold-start strategy (including the schema-validation library and policy; owner decision of 2026-12-20: objects plus an optional read-only SQLite `:memory:` query index, full rebuild without cache, JsonSchema.Net, validation policies P-a and P-c) | DEC 4a3b078a, together with the D6 DEC | SQLite rather than DuckDB (relevant: the query index is SQLite); sqlite-vec for embeddings (relevant, no longer an open question by premise); networkx layering for hard graph algorithms becomes "a .NET graph library or own code" (open question, D1 = C#); type-level write locks; one shared core library with thin REST and MCP layers; "rebuild everything, persist nothing" (still valid: full rebuild, no cache) |
| D3 | Storage layout: sharded JSONL, shard width (owner decision of 2026-12-20: 3 characters), storage providers for attachments | DEC a6235507 | shard by the entity's own id, never by `src`/`dst` |
| D4 | Change detection, including failure isolation per line with read-only shards (design decision S7, not measured; owner decision of 2026-12-20: throttled stat sweep plus watcher) | DEC 3cccd4cb | git-independent detection; stat before hash; watcher debounce (100 to 300 ms, carried forward into the D4 design points); shard-level watch bound and in-memory manifest (the watcher option is chosen, so these are carried forward, not open questions) |
| D6 | Git workflow: commits at stable states by the user, with measured limits (owner decision of 2026-12-20: feasible with limits, no assumed change volume) | DEC 4a3b078a, together with the D2/D5 DEC (the "one git commit per API write" part) | none |

DEC 2c4a32c5 stays accepted with an `## Updates` entry (REQ-005). The storage-provider model and the "commit at stable states" workflow were agreed in the 2026-12-13 design discussion; they are recorded in these DECs as context, not re-decided. Each DEC states that its decision holds on all five host runs, with the range over the host runs and, where relevant, the weakest host run (REQ-004, owner decision of 2026-12-20).

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: overall approach; stays accepted with an `## Updates` entry (added 2026-12-21, Task 130.110).
- DEC a6235507-22fa-4aed-a45e-d9707c0f13bd: storage layout; superseded on 2026-12-21 by DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, with carried-forward parts.
- DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44: derived state and query layer; superseded on 2026-12-21 by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (D2/D5) and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (D6) together, with carried-forward parts.
- DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef: change detection; superseded on 2026-12-21 by DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, with carried-forward parts.
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: implementation language (D1); accepted on 2026-12-21, supersedes nothing.
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: type definitions; from the REQ walkthrough (Task 135.110), refines DEC 2c4a32c5; accepted on 2026-12-22.
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: write concurrency, single writer; from the REQ walkthrough (Task 135.110), corrects the carried-forward type-level write lock of DEC d44f7a55; accepted on 2026-12-22.

### Task List

#### Phase 100: Preparation

- [x] Task 100.100: Create branch `feat-4-spike-cmp` from `origin/dev` at or after merge commit 1249029 (PR #16), after FEAT feat-1-spike-cs, FEAT feat-2-spike-py, FEAT feat-5-spike-dgx2 and the final pull request of FEAT feat-3-spike-base are merged. Done on 2026-12-20, from `dev` at b8c69d4.
- [x] Task 100.110: Refine this plan against the current `spike/perf/README.md` and the RESULTS.md reports with `dgx2`: presentation (charts, depth of analysis) and added context only, without changing the verdict method; record the changes as an `## Updates` entry and have the owner review them. Approved by the owner on 2026-12-20; the "Comparison layout" stands as written (Decisions Made).

#### Phase 110: Consolidation

- [x] Task 110.100: Consolidate and validate all result records and run the completeness check with the tools named in REQ-001; list records outside the matrix for information (REQ-001). Done on 2026-12-20 with `.specmgr/feat/feat-4-spike-cmp/check_completeness.py`, which runs `check_results.py`, both `check_matrix.py` tools per host run and `check_m7_shared.py`; output in `.specmgr/feat/feat-4-spike-cmp/completeness.md`: 152 files, 316 555 records, 0 problems; RM 13 complete on all five host runs (`csharp` 20 370, `python` 28 740, `shared` M7 2 220 cells; 0 incomplete; 0 records that are not `ok` in M1 to M7); the records outside the matrix are listed there.
- [x] Task 110.105: Owner decisions before any rerun: issue #11 (fix and rerun warm M6c/M6c-o, or report them as suspect because T1 for the cache options is judged cache-cold), issue #17 (land first or not), and the M2 grouping of REQ-001; record them in Decisions Made. Decided by the owner on 2026-12-20 (Decisions Made): issue #11 no fix and no rerun, warm M6c/M6c-o reported as suspect; issue #17 lands only if a rerun becomes necessary; the effect of the M2 grouping is stated, and it is resolved only if a rerun becomes necessary.
- [x] Task 110.110: Close gaps that matter for a decision by fixes and reruns under TSK f4c94fce R1 to R10, regenerate the affected RESULTS.md, update the generators' commit descriptions and add the owning features' `## Updates` entries (REQ-009). Done on 2026-12-20: no rerun needed. The completeness check found no gap (0 incomplete RM 13 cells, no `stopped`, `skipped` or `failed` record in M1 to M7), and under the decisions of Task 110.105 issue #11 needs no rerun. No RESULTS.md, generator or owning feature changed.

#### Phase 120: Comparison

- [x] Task 120.100: Write the comparison tables, M3 p50 next to p99, the scaling and worker-count analysis with background load, the combined read latency and staleness, the M7 extrapolation with the T7 margin, and the caveats section (REQ-002). Done on 2026-12-20: `.specmgr/feat/feat-4-spike-cmp/make_comparison.py` generates every table of `comparison.md` (810 212 bytes, deterministic). Its self-check found all 6 720 verdict cells equal to the generators' verdict engines and all 170 summary rows equal to the three RESULTS.md reports. The body passes `validate(type="txt")` (Updates of 2026-12-20 15:35).
- [x] Task 120.110: Write the evidence, options, "not covered" items, unexplained findings and one recommendation per question and host run, and the D6 feasibility statement (REQ-003). Done on 2026-12-20 as a draft for the owner review: prose source `comparison-prose.md`, merged into `comparison.md` (sections 1, 6, 7 and 8). The owner inputs of the draft (the D1 preference and the D6 change volume per stable state) were answered in the owner review (Task 120.120).
- [x] Task 120.120: Owner review of the comparison; record the outcome per question in Decisions Made. Done on 2026-12-20: the owner decided D1 to D6, the register question and the layout deviations item by item (Decisions Made of 2026-12-20 16:50); the decisions are applied to the comparison (an "Owner decision" subsection per question, section 1, the corrected section 5.4, register U5, new section 5.5).
- [x] Task 120.130: Owner decision on the host runs the DECs are based on; record it in Decisions Made (REQ-004). Amended by owner decision of 2026-12-20 (formerly "Owner chooses the target host run"): there is no single target host run; all five host runs are reference classes, and each DEC states that its decision holds on all five with the range over the host runs and, where relevant, the weakest host run with its reason. The decision method (per host run, no overall verdict) is unchanged. Done on 2026-12-20 (Decisions Made of 2026-12-20 16:50).
- [x] Task 120.135: Owner decision on the raw data outside git; carry it out by archiving it on the orphan branch `archive/spike-perf-raw` after a read-only inventory of the hosts, a scan for sensitive content and the owner's OK before the push (REQ-006). Decided on 2026-12-20 (Decisions Made of 2026-12-20 16:50); done on 2026-12-20: inventory, scan, one redaction with the owner's OK, branch pushed as commit c17cc304 (Updates of 2026-12-20 17:09).
- [x] Task 120.140: Store the comparison and the three RESULTS.md reports as TXT documents; tag and push `spike-perf-results` (REQ-008). TXTs created: 477c41a8-79fb-4fb5-8334-fbe3e7ea702d (comparison), b24ac8ee-ed13-4d39-b455-eb4880ed8e4f (shared RESULTS), ee74c211-60b0-43e3-9640-cb034b488cb3 (C# RESULTS), 42b34b6b-fe39-4af9-949c-579faeb3f234 (Python RESULTS) on 2026-12-20 (Updates of 2026-12-20 18:15). Tag `spike-perf-results` on 83f1e28b pushed on 2026-12-20 with the owner's OK (Updates of 2026-12-20 21:47).

#### Phase 130: Decisions

- [x] Task 130.100: Create the DECs with the specmgr tools, carrying forward the still-valid parts under `## More Information` (REQ-004). DECs created: 1b5181b9-4156-49a3-9b55-92d25b6348ff (D1), d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (D2/D5), 0256d6fe-e130-4d77-a48c-2201ef13b856 (D3), 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (D4), 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (D6), status `draft`, on 2026-12-20; all five validate, lint, parse and resolve their references (Updates of 2026-12-20 22:12).
- [x] Task 130.105: Owner acceptance of the DECs. Done on 2026-12-21: the owner accepted all five DECs and the six points flagged at Task 130.100 (Decisions Made of 2026-12-21 09:50).
- [x] Task 130.110: After acceptance, mark the superseded DECs with two-way links and add the `## Updates` entry to DEC 2c4a32c5 (REQ-005). Done on 2026-12-21: five DECs `accepted`, DEC a6235507, DEC 4a3b078a and DEC 3cccd4cb `superseded` with two-way links and `## Updates` entries; DEC 2c4a32c5 kept accepted with its `## Updates` entry (owner option A) (Updates of 2026-12-21 09:50).

#### Phase 135: Specification Cleanup

- [x] Task 135.100: REQ walkthrough with the owner (REQ-010): review each REQ in `docs/req/` one at a time against the accepted DECs; the owner decides keep, change, or reject/supersede; record each outcome with its reason and deciding DEC in Decisions Made (orchestrator-led). Done on 2026-12-21: all 20 REQs reviewed (Decisions Made of 2026-12-21 15:58).
- [x] Task 135.110: Apply the REQ outcomes with the specmgr tools (REQ-010): change the REQs to be changed, set the status of rejected or superseded REQs, create new REQs, and record the reason and the deciding DEC in each REQ's `## Updates` (amended: `## Notes`, REQ-010); `specmgr lint` passes. Done on 2026-12-21 (Updates of 2026-12-21 15:58): kept REQ c7f59a15, 7875b04d, 2fdb2f37, 96bbe6fb; rewritten REQ 36c8e9c5, 7eeb13d8, 3d4b0381, 06f32855, 0acf8b18, d20e1a61, fd11706d, cbad3818, 6d237d5a, 64d52fab; superseded REQ 427c23c8, aa717653, 41498f3b, e40ca5ca, 4d76e656, d851888c; new REQ 1676df3d, 2026f706, 8e0cf285, dbf313a2, 8500785d, 236762c5, cf5e9eaf, 2d49ee21, 18ddd689, 31526585, 9e7296c6, 3595f46a, c555b7c1, 48bb3b36, 82eed120, 74be7451; new draft DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (type definitions) and DEC ad34e8d1-ba76-4176-affc-31f843d94961 (write concurrency), with `## Updates` entries in DEC 2c4a32c5 and DEC d44f7a55.
- [x] Task 135.120: VCR changes (REQ-011): delete the VCRs of rejected or superseded REQs, update the VCRs of changed REQs, create VCRs for new REQs, with acceptance criteria taken from the spike thresholds where applicable; check that every VCR verifies an existing, non-rejected REQ or UC; `specmgr lint` passes. Done on 2026-12-22 (Updates of 2026-12-22 18:52): deleted VCR 33cbec49 (REQ 4d76e656, superseded); updated VCR 25767710 (REQ 06f32855), VCR 414c04ff (REQ d20e1a61), VCR 7f0c025c (REQ 0acf8b18), VCR 9afa4d28 (REQ 64d52fab, partial); reviewed and updated VCR 777faed9 (REQ c7f59a15, kept; git and file-layout criteria contradicted the DECs); new VCR 39964626 (REQ 1676df3d), ff131e0d (REQ 2026f706), 076c5618 (REQ 8e0cf285), 5bd9544e (REQ dbf313a2), b50dc3a7 (REQ 8500785d), 63283550 (REQ 236762c5), a4752a32 (REQ cf5e9eaf), 609d6537 (REQ 2d49ee21), f0ca818c (REQ 18ddd689), 8d494281 (REQ 31526585), eca02b08 (REQ 9e7296c6), 3bd30136 (REQ 3595f46a), 36719e74 (REQ c555b7c1), d4639566 (REQ 48bb3b36, partial), a6559738 (REQ 82eed120), 4e4ff198 (REQ 74be7451). No VCR (not required by REQ-011, owner to decide): REQ 36c8e9c5, 7eeb13d8, 3d4b0381, fd11706d, cbad3818, 6d237d5a, 7875b04d, 2fdb2f37, 96bbe6fb.
- [ ] Task 135.130: RSK walkthrough and updates (REQ-012): with the owner, update each RSK's residual assessment, strategy, mitigation and status from the DECs and the spike figures, citing them; `specmgr lint` passes. Partly done on 2026-12-22 (owner decision, Decisions Made of 2026-12-22 18:37): RSK 8401d706-a3dd-4205-9675-f73daec6d144 is refocused on the full rebuild and closed, and the new RSK 37596920-945b-46e1-a92b-6dad019d6c15 (Cold-Start Cost of Re-Embedding, open) is created; remaining: the walkthrough of RSK 380eb6dc, RSK 6342b261 and RSK 861a5931 and the owner review of the new RSK 37596920.

#### Phase 140: Close-Out

- [ ] Task 140.100: Owner decisions about `spike/` and the host data; carry them out, including the AGENTS.md pointer change if `spike/` is archived or deleted (REQ-006).
- [ ] Task 140.110: List the affected documents in this plan and open the follow-up GitHub issue (REQ-007).
- [ ] Task 140.115: With owner approval, set the final status of TSK f4c94fce and TXT e552cecc, and close issue #4 (via the pull request of Task 140.120).
- [ ] Task 140.120: Open a pull request into `dev` and merge after approval.

## Progress

### Current Status

**As of 2026-12-22**: Phases 100, 110, 120 and 130 are done (120.130 as amended: no single target host run; 120.135: raw data archived on the orphan branch `archive/spike-perf-raw`, commit c17cc304; 120.140: the four TXTs of REQ-008 are stored — comparison TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d, RESULTS TXTs b24ac8ee-ed13-4d39-b455-eb4880ed8e4f, ee74c211-60b0-43e3-9640-cb034b488cb3, 42b34b6b-fe39-4af9-949c-579faeb3f234 — and the annotated tag `spike-perf-results` on 83f1e28b is on GitHub). The five DECs are accepted by the owner (Task 130.105) — D1 DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff, D2/D5 DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, D3 DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, D4 DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, D6 DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f — and DEC a6235507, DEC 4a3b078a and DEC 3cccd4cb are superseded with two-way links; DEC 2c4a32c5 stays accepted with its `## Updates` entry (Task 130.110; Updates of 2026-12-21 09:50). By owner decision of 2026-12-21 the specification cleanup (REQ, VCR, RSK) is part of this feature (Phase 135, REQ-010 to REQ-012). Tasks 135.100 and 135.110 are done (Decisions Made and Updates of 2026-12-21 15:58): of the 20 REQs, 4 kept, 10 rewritten, 6 superseded; 16 new REQs; two new DECs, DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (type definitions) and DEC ad34e8d1-ba76-4176-affc-31f843d94961 (write concurrency); ACC-009 met. On 2026-12-22 (Decisions Made and Updates of 2026-12-22 18:37) the owner accepted DEC 39d5bf8d and DEC ad34e8d1; the four accepted spike DECs d44f7a55, 1aa08a7f, 0256d6fe and 9bfe464d got an `## Updates` entry on the REQ outcomes; GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde is rewritten (scope widened to this GOL); RSK 8401d706-a3dd-4205-9675-f73daec6d144 is refocused on the full rebuild and closed, and the new RSK 37596920-945b-46e1-a92b-6dad019d6c15 (Cold-Start Cost of Re-Embedding) is open. Task 135.120 is done (Updates of 2026-12-22 18:52): VCR 33cbec49 deleted, five VCRs updated (among them VCR 777faed9 after review), 16 new VCRs, one per new REQ; 21 VCRs, each verifying a non-superseded REQ; spike thresholds T1, T3, T4 and T5 used as acceptance limits; ACC-010 met. Next steps:

- Task 135.130: walkthrough of RSK 380eb6dc, RSK 6342b261 and RSK 861a5931 with the owner, and owner review of the new RSK 37596920-945b-46e1-a92b-6dad019d6c15.
- Owner decision on the VCR gap: 9 non-superseded REQs have no VCR (REQ 36c8e9c5, 7eeb13d8, 3d4b0381, fd11706d, cbad3818, 6d237d5a, 7875b04d, 2fdb2f37, 96bbe6fb); REQ-011 does not require them.
- Then Phase 140 (close-out).
- Merge `feat-4-spike-cmp` into `dev` with a merge commit (not a squash), so that the tagged commit stays reachable.

### Blockers

- [x] Owner review of this plan: approved on 2026-12-13 (Decisions Made of FEAT feat-3-spike-base), the `dgx2` amendment on 2026-12-17, and the third-refinement revision on 2026-12-20.
- [x] Results of FEAT feat-1-spike-cs, FEAT feat-2-spike-py and FEAT feat-3-spike-base: merged (PR #6, PR #10, PR #14).
- [x] Results of FEAT feat-5-spike-dgx2: merged (PR #16, merge commit 1249029, 2026-12-20).

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-22 18:52:55.979+01:00 - VCRs aligned with the REQ walkthrough (Task 135.120)

Applied REQ-011 with the specmgr MCP tools only (`delete`, `update`, `edit`, `create_vcr`):

- Deleted: the VCR with id 33cbec49-263d-4dbf-981d-3a52836100e9 (REQ 4d76e656, superseded by REQ 82eed120 and REQ 74be7451); its chain and planted-path criteria are carried over into the new VCR of REQ 82eed120.
- Updated to the rewritten REQs (id kept, `## Updates` entry each): VCR 25767710 (REQ 06f32855), VCR 414c04ff (REQ d20e1a61; title now "Per-Line ...", file name keeps the old slug), VCR 7f0c025c (REQ 0acf8b18), VCR 9afa4d28 (REQ 64d52fab; reduced to what is decidable, coverage partial until the embedding DEC and RSK 37596920).
- Reviewed: VCR 777faed9 (REQ c7f59a15, kept); its criteria contradicted the accepted DECs (git commits per write, a links directory with one file per edge, "ABI"), so it was updated; review outcome in its `## Updates`.
- New (status `draft`), one per new REQ: VCR 39964626 (REQ 1676df3d), VCR ff131e0d (REQ 2026f706), VCR 076c5618 (REQ 8e0cf285), VCR 5bd9544e (REQ dbf313a2), VCR b50dc3a7 (REQ 8500785d), VCR 63283550 (REQ 236762c5), VCR a4752a32 (REQ cf5e9eaf), VCR 609d6537 (REQ 2d49ee21), VCR f0ca818c (REQ 18ddd689), VCR 8d494281 (REQ 31526585), VCR eca02b08 (REQ 9e7296c6), VCR 3bd30136 (REQ 3595f46a), VCR 36719e74 (REQ c555b7c1), VCR d4639566 (REQ 48bb3b36), VCR a6559738 (REQ 82eed120), VCR 4e4ff198 (REQ 74be7451).
- Spike thresholds as acceptance limits (C# on the five reference host runs, reference data sets s1m and s12m, width 3; `spike/perf/README.md` section 14, TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d): T1 for REQ 06f32855 (cold, without validation) and REQ 2d49ee21 (P-a, warm as in M1b), T3 for REQ c555b7c1 (expected to fail on `jsys1` at s12m, U1), T4 and T5 for REQ 82eed120; the watcher staleness (TXT section 5.3) against the configured throttle interval for REQ 0acf8b18; T2, T6 and T7 figures are information only.
- Coverage: 19 VCRs `full`, 2 `partial` (VCR 9afa4d28: embedding design open; VCR d4639566: storage-provider model open).
- REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2: `## Notes` line of 2026-12-22 that DEC ad34e8d1 was accepted on 2026-12-22; statement unchanged.
- Gap, for the owner: these 9 non-superseded REQs have no VCR (REQ-011 does not require one, because they had none before): REQ 36c8e9c5, 7eeb13d8, 3d4b0381, fd11706d, cbad3818, 6d237d5a (rewritten) and 7875b04d, 2fdb2f37, 96bbe6fb (kept).
- Checks: `specmgr lint` on this plan, all 21 VCRs and all 36 REQs: 58 linted, 0 failed, layout 0; `parse_vcr` parses all 21 VCRs; `list_references` 0 errors for each of the 21 VCRs; every `## Verifies` names one of the 30 non-superseded REQs (21 distinct REQs); `make_comparison.py --check` exits 0 (6 720 verdict cells, 260 summary rows equal; 846 049 bytes).
- Task 135.120 and ACC-010 ticked.

#### 2026-12-22 18:40:19.000+01:00 - New DECs accepted, spike DECs refreshed, GOL 1585066f rewritten, RSK 8401d706 split (Phase 135)

Applied the owner decisions of 2026-12-22 (Decisions Made of 2026-12-22 18:37) with the specmgr MCP tools only (`set_status`, `edit`, `update`, `create_rsk`):

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d and DEC ad34e8d1-ba76-4176-affc-31f843d94961: `draft` → `proposed` → `accepted`; `## Updates` entry "Accepted by the owner on 2026-12-22 (FEAT feat-4-spike-cmp)"; in `### Confirmation` "Owner acceptance of this DEC (pending)" changed to "(given on 2026-12-22, FEAT feat-4-spike-cmp)".
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: one `## Updates` entry each with the outcome of every REQ listed under `### Requirements` (d44f7a55: REQ 4d76e656 superseded by REQ 82eed120 and REQ 74be7451, REQ 06f32855 and REQ 6d237d5a rewritten; 1aa08a7f: REQ d20e1a61 and REQ fd11706d rewritten; 0256d6fe: REQ 41498f3b superseded by REQ c555b7c1 and, for attachments, REQ 48bb3b36; 9bfe464d: REQ d851888c superseded by REQ 18ddd689); bodies otherwise unchanged.
- GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde: rewritten in place, title "Keep Graph Data Precisely Trackable in Version Control", priority 10, tag `version-control` added, `## Related Artifacts` (REQ cbad3818, REQ 18ddd689, REQ 2fdb2f37; DEC 0256d6fe, DEC 9bfe464d, DEC d44f7a55, DEC 2c4a32c5) added, change recorded in `## Notes`; status stays `draft`. The file name keeps its old slug (`...-in-git`).
- RSK 8401d706-a3dd-4205-9675-f73daec6d144: rewritten as "Cold-Start Degradation from Full Rebuild" (cause, mitigation with the spike figures of TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d sections 5.5 and 6.5, residual Probability 1, Impact 2, DEC d44f7a55 instead of DEC 4a3b078a as basis, split note in `## More Information`); status `open` → `mitigating` → `closed` (the RSK state machine does not allow `open` → `closed`). The file name keeps its old slug.
- New RSK 37596920-945b-46e1-a92b-6dad019d6c15 "Cold-Start Cost of Re-Embedding" (status `open`); the RSK format has no `## Related Artifacts`, so its links (REQ 64d52fab, DEC d44f7a55, RSK 8401d706) are in `## More Information`.
- REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f: `### Risks` links the new RSK 37596920 and carries the new title of RSK 8401d706; `## Notes` entry of 2026-12-22.
- Plan: Scope (Included and Out of Scope), REQ-007, REQ-012, ACC-011 (five RSKs), Related Decisions (DEC 39d5bf8d, DEC ad34e8d1), Task 135.130 (partly done, not ticked), Current Status, this entry and Decisions Made.
- Not changed: VCRs, UCs, other GOLs, RSK 380eb6dc, RSK 6342b261, RSK 861a5931. Other documents still name GOL 1585066f and RSK 8401d706 by their old titles in link lines (for example DEC 0256d6fe, DEC 9bfe464d, DEC d44f7a55, REQ 06f32855); the ids resolve.
- Checks: `specmgr lint` on this plan, all DECs, REQs, GOLs and RSKs: 57 linted, 0 failed, layout 0; `parse_gol`, `parse_rsk` and `parse_req` parse GOL 1585066f, both RSKs and REQ 64d52fab, `parse_dec` parses DEC 39d5bf8d and DEC ad34e8d1, and the four other DECs and this plan pass the model-level full parse of `specmgr lint`; `list_references` 0 errors for each changed or new document and this plan; statuses: DEC 39d5bf8d and DEC ad34e8d1 `accepted`, RSK 8401d706 `closed`, RSK 37596920 `open`; `make_comparison.py --check` exits 0 (6 720 verdict cells, 260 summary rows equal; 846 049 bytes).

#### 2026-12-21 15:58:54.000+01:00 - REQ walkthrough recorded and applied (Tasks 135.100, 135.110)

- Task 135.100: the owner's walkthrough of all 20 REQs on 2026-12-21 is recorded in Decisions Made of 2026-12-21 15:58.
- Task 135.110: applied with the specmgr MCP tools only (`create_req`, `create_dec`, `update`, `edit`, `set_status`). Each REQ records its outcome, the date, the reason and the deciding DEC in a `## Notes` bullet: the REQ format has no `## Updates` section (REQ-010, ACC-009 and this task named `## Updates`; amended in place to `## Notes`). Superseded and replaced DECs in REQ links are replaced by the accepted DECs; the old DEC is named in the Notes.
  - Kept (4, status `draft`): REQ c7f59a15-31f8-4f10-adc4-becd73deb675, REQ 7875b04d-3141-4c52-a613-78c4dcf952ed, REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132, REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5.
  - Rewritten (10, status `draft`): REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393 (retitled "REST and MCP as Thin Wrappers", priority 10 to 30), REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9, REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56, REQ 06f32855-c050-4fcd-8538-a3550ccff070, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, REQ d20e1a61-7dad-4978-812b-53f35287acf4 (retitled "Per-Line Parse and Validation Failure Isolation"), REQ fd11706d-0152-4319-aa9c-d9bb6935abed (retitled "Change Detection through Two Directory Watches and a Throttled Sweep"), REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (retitled "Deterministic Plain-Text Storage of All Entities"), REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2 (retitled "Single Writer Lock"), REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f. The file names of the retitled REQs keep their old slugs (the tools do not rename files; `specmgr lint` layout 0).
  - Superseded (6): REQ 427c23c8-e353-43f2-bb06-b361de9e1e1d, REQ aa717653-f7a0-49cb-a992-051fd93f3ac3, REQ 41498f3b-3061-43d1-b910-44cc5d859409, REQ e40ca5ca-23be-4d13-b0dc-2012548312b5, REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f, REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b. The REQ status machine of specmgr allows `draft` only to `proposed` or `rejected` and `proposed` only to `accepted`, `draft` or `rejected`, so each went `draft` → `proposed` → `accepted` → `superseded` in one sequence on 2026-12-21 (the intermediate `accepted` is a tool step, not an owner acceptance).
  - New (16, status `draft`, Level `SRS`, Source "FEAT feat-4-spike-cmp, REQ walkthrough with the owner on 2026-12-21"; priority 10 high, 20 medium, 30 lower, as in the existing REQs): REQ 1676df3d-7581-406f-8367-df24cb780bb6 Core Library as the Single Implementation (10); REQ 2026f706-e8cd-42c7-be67-db7746c16374 Typed Entity (10); REQ 8e0cf285-e2d4-4a31-b1e2-cdf55f7d36f7 Cascade Delete (10); REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 Edge Type Endpoint Constraints (10); REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff C# Types (20); REQ 236762c5-58b5-4546-ae8c-b35fa6c2918b Classes from JSON Schema (10); REQ cf5e9eaf-f960-46e2-8cb2-525fdb7986d9 Type Discovery (20); REQ 2d49ee21-71f5-41a3-9c2a-08a3207b2a9c Validation Policy (20); REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37 Operation Without Git (10); REQ 31526585-df4d-4fd1-b44c-ee0ba972466f Supported Platforms: Linux (10); REQ 9e7296c6-675f-4448-8430-00ca4b0a18a6 Supported Platforms: Windows and macOS (30); REQ 3595f46a-0f4e-4a7e-b64b-4c21f0fb460a No Lost Updates on Shard Rewrite (10); REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 Sharded JSONL Storage Layout (10); REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 Attachments by URI (30); REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa Multi-Hop Traversal on the In-Memory Graph (10); REQ 74be7451-2b4a-4173-827f-098ccf795fe4 Optional Read-Only SQL Query Index (20).
  - New DECs (status `draft`, awaiting owner acceptance): DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d Type Definitions: JSON Schema or C# Class per Type, Never Both; DEC ad34e8d1-ba76-4176-affc-31f843d94961 Write Concurrency: Single Writer. Both cite TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d with its section where they give figures.
  - `## Updates` entries (body otherwise unchanged): DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (sub-decision on type schemas refined by DEC 39d5bf8d) and DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (carried-forward type-level write lock corrected by DEC ad34e8d1).
- Not changed: VCRs, RSKs, UCs, GOLs, PRB, QA, diagrams, AGENTS.md. The accepted DECs 0256d6fe, 1aa08a7f, d44f7a55 and 9bfe464d still name some REQs by their old titles in `### Requirements` (bodies not changed here).
- Checks: `specmgr lint` on all 36 REQs, all 11 DECs and this plan: 0 failed, layout 0; `parse_req` and `parse_dec` parse every REQ and DEC; `list_references` 0 errors for every REQ and DEC; statuses: 6 REQs `superseded`, 30 `draft`; new DECs `draft`; `make_comparison.py --check` exits 0 (6 720 verdict cells, 260 summary rows equal; 846 049 bytes).
- Tasks 135.100 and 135.110 and ACC-009 ticked.

#### 2026-12-21 09:50:00.000+01:00 - Phase 130 done: DECs accepted, old DECs superseded (Tasks 130.105, 130.110); scope extended (Phase 135)

- Task 130.105: the owner accepted the five DECs on 2026-12-21 (Decisions Made of 2026-12-21 09:50). `set_status` through `proposed` to `accepted` for DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff, DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: the DEC status machine of specmgr allows `draft` only to `proposed` or `rejected`, so each DEC went `draft` → `proposed` → `accepted` (both steps on 2026-12-21, after the owner's acceptance).
- Task 130.110: `set_status` `superseded` for DEC a6235507-22fa-4aed-a45e-d9707c0f13bd, DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 and DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef, after the acceptance. Body changes through the specmgr `edit` tool only:
  - Old DECs: a new `### Decisions` subsection (before `### Goals`) in `## Related Artifacts` that names the superseding DEC(s) as `DEC <uuid>: <title>` with a note "Supersedes this DEC as of 2026-12-21"; a "Superseded" `## Updates` entry naming the new DEC(s) and pointing to the carried-forward parts under `## More Information` of the new DEC. No other part of the old bodies changed.
  - New DECs: the note under the old DEC in `### Decisions` changed from "To be superseded … not yet marked" to "Superseded by this DEC … as of 2026-12-21"; the matching `### Consequences` bullet of D2/D5, D3, D4 and D6 changed from "will supersede … after owner acceptance" to "supersedes … as of 2026-12-21" (same statement, tense only); an "Accepted" `## Updates` entry (D1: acceptance only, it supersedes nothing).
  - DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: stays `accepted`; one `## Updates` entry per the owner's option A (Decisions Made of 2026-12-21 09:50); no other body change.
- Plan amended for the scope extension (owner decision of 2026-12-21): Scope, REQ-007, new REQ-010 to REQ-012, new ACC-009 to ACC-011, new Phase 135 (Tasks 135.100 to 135.130), Blocks, Related Decisions (now past tense). Tasks 130.105 and 130.110 and ACC-004 and ACC-005 ticked.
- Checks: `specmgr lint` on the nine DECs and this plan: 10 linted, 0 failed, layout 0; `parse_dec` and `get_dec` parse all nine DECs; `parse_feat` parses this plan; `list_references` 0 errors for each DEC (a6235507: 4, 4a3b078a: 5, 3cccd4cb: 4, 2c4a32c5: 7, 1b5181b9: 14, d44f7a55: 20, 0256d6fe: 19, 1aa08a7f: 17, 9bfe464d: 16 references); status: five new `accepted`, three old `superseded`, 2c4a32c5 `accepted`; `make_comparison.py --check` exits 0 (6 720 verdict cells, 260 summary rows equal; 846 049 bytes).

#### 2026-12-20 22:12:00.000+01:00 - Phase 130 part 1: the five DECs created as drafts (Task 130.100 done)

- Route: the specmgr MCP server (`uvx --from 'biz-dfch-specmgr[mcp]' specmgr mcp`) driven over stdio JSON-RPC by a scratch script outside the repository (as in Task 120.140): `validate(type="dec")` of every body (with and without the cross-references), `create_dec` of the five DECs in the order D1, D2/D5, D3, D4, D6 (cross-references to the new DECs left out), then a whole-body `update` of each that adds the cross-references with the real ids. Every stored body equals the submitted final body byte for byte. Status `draft` (the tool default); no `set_status`; the old DECs are untouched.
- DECs created (each states that it holds on all five host runs, with the range over the host runs and the weakest host run; options with pros and cons; unexplained findings and "not covered"; references in tag form to the four TXTs, FEAT feat-4-spike-cmp, the tag `spike-perf-results` and issues #1 to #4; all numbers from TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d with its section):
  - D1: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff "Implementation Language: C# / .NET 10", `docs/dec/en/1b/1b5181b9-4156-49a3-9b55-92d25b6348ff-implementation-language-c-net-10.md`, 14 982 bytes. Supersedes nothing.
  - D2/D5: DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 "In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start", `docs/dec/en/d4/d44f7a55-6234-47ba-b0b8-a7fcae1b06b9-in-memory-model-and-cold-start-objects-with-an-optional-read.md`, 24 565 bytes. Will supersede DEC 4a3b078a together with the D6 DEC (pending, Task 130.110).
  - D3: DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 "Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards", `docs/dec/en/02/0256d6fe-e130-4d77-a48c-2201ef13b856-storage-layout-sharded-jsonl-with-3-character-id-prefix-shar.md`, 16 665 bytes. Will supersede DEC a6235507 (pending).
  - D4: DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 "Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line", `docs/dec/en/1a/1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5-change-detection-throttled-stat-sweep-plus-filesystem-watche.md`, 17 913 bytes. Will supersede DEC 3cccd4cb (pending).
  - D6: DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f "Git Workflow: Commits at Stable States by the User, Feasible with Limits", `docs/dec/en/9b/9bfe464d-7e78-42f9-8a59-c8467cfcb92f-git-workflow-commits-at-stable-states-by-the-user-feasible-w.md`, 14 541 bytes. Will supersede DEC 4a3b078a together with the D2/D5 DEC (its "one git commit per API write" part; pending).
- Carried forward under `## More Information`, verbatim with DEC id and section (each quote checked by script as a substring of the old DEC):
  - D2/D5 from DEC 4a3b078a: SQLite rather than DuckDB (`### Confirmation` and `## Decision Outcome`), sqlite-vec for embeddings (`## Decision Outcome`), type-level write locks (`## Decision Outcome`), one shared core library with thin REST and MCP layers (`## Decision Outcome`; its last clause "every API-driven write produces exactly one git commit" is replaced by D6), "rebuild everything, persist nothing" (`## Decision Outcome` and `### Consequences`), the networkx layering (`## Decision Outcome`; premise gone, recorded as an open question).
  - D3 from DEC a6235507: shard by the entity's own id, never by `src`/`dst` (`## Decision Outcome` and `### Consequences`).
  - D4 from DEC 3cccd4cb: git-independent detection (`## Decision Outcome` and `## Decision Drivers`), stat before hash (`## Decision Outcome`), watcher debounce 100 to 300 ms, shard-level watch bound and in-memory manifest (`## Decision Outcome` and `### Consequences`); the per-file failure isolation is quoted as replaced (per line with read-only shard, S7).
  - D1 and D6: nothing carried forward; D1 quotes DEC 4a3b078a `### Consequences` (language, format and watcher left open) as context, D6 quotes the replaced "one git commit per API write" part.
- Open questions recorded: D1: second toolchain and replaced repository scaffold, embeddings through ONNX Runtime or a Python sidecar, a .NET graph library or own code. D2/D5: a .NET graph library or own code; embedding computation in C# and embedding rebuild time; where embeddings live when the switchable index is switched off (raised by the implementer, not decided by the owner); write-lock granularity finer than per type under sharded JSONL. D3: storage-provider design; inode and file-count limits at 8 192 shard files. D4: throttle interval value; recognition of own writes; network filesystems. D6: none besides the mitigations named, not decided.
- Cross-references between the new DECs in `## Related Artifacts` `### Decisions` (D3 and D4 each other, D2/D5 and D6 each other, plus the others where they depend); the old DECs are listed with the note "to be superseded ... after owner acceptance (Task 130.110); not yet marked". No old DEC was changed.
- Checks: `validate(type="dec")` valid for all ten bodies (before create and before update); `specmgr lint` on the five DECs and this plan: 6 linted, 0 failed, layout 0; `parse_dec` and `get_dec` parse all five; `list_references` for each DEC: 14, 20, 19, 17 and 16 references, 0 errors.
- Noticed: the tool names the new DEC files `<uuid>-<slug>.md` without the `dec-` prefix of the four existing DECs (the TXTs of Task 120.140 have no prefix either); `specmgr lint` reports no layout problem, so the file names are left as the tool wrote them.

#### 2026-12-20 21:47:00.000+01:00 - Tag `spike-perf-results` pushed (Task 120.140 done, ACC-008 met)

- With the owner's OK: annotated tag `spike-perf-results` (tag object c8b8c47f) on commit 83f1e28b55c0b095509244552eea43508500c91a, message naming FEAT feat-4-spike-cmp REQ-008, the four TXT ids and `archive/spike-perf-raw` c17cc304. Branch `feat-4-spike-cmp` and the tag pushed; `git ls-remote` shows the tag on GitHub, peeled to 83f1e28b.
- Task 120.140 is done and ACC-008 is met: the four TXTs exist, parse, name the tag, and the tag exists on GitHub before any DEC is created. Phase 120 is complete; Phase 130 (DECs) may start.

#### 2026-12-20 18:15:00.000+01:00 - Phase 120 part 3: the four TXTs of REQ-008 stored (Task 120.140, tag still open)

- Route: the specmgr MCP server (`uvx --from 'biz-dfch-specmgr[mcp, similarity]' specmgr mcp`) driven over stdio JSON-RPC by a scratch script outside the repository (as in the Updates of 2026-12-20 15:35): `validate(type="txt")`, then `create_txt` for the three RESULTS TXTs, then the comparison TXT (it names the three RESULTS TXT ids), then a whole-body `update` of each RESULTS TXT that adds the reference to the comparison TXT. Before: PR #21 merged into this branch, comparison regenerated (f941ac81).
- TXTs created (status `draft`, the tool default):
  - TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d "Perf Spike: Comparison": `docs/txt/en/47/477c41a8-79fb-4fb5-8334-fbe3e7ea702d-perf-spike-comparison.md`, 847 908 bytes; from `.specmgr/feat/feat-4-spike-cmp/comparison.md`.
  - TXT b24ac8ee-ed13-4d39-b455-eb4880ed8e4f "Perf Spike: Results (shared, M7 and base)": `docs/txt/en/b2/b24ac8ee-ed13-4d39-b455-eb4880ed8e4f-perf-spike-results-shared-m7-and-base.md`, 47 919 bytes; from `spike/perf/results/shared/RESULTS.md`.
  - TXT ee74c211-60b0-43e3-9640-cb034b488cb3 "Perf Spike: Results (C# / .NET 10)": `docs/txt/en/ee/ee74c211-60b0-43e3-9640-cb034b488cb3-perf-spike-results-c-net-10.md`, 363 781 bytes; from `spike/perf/results/csharp/RESULTS.md`.
  - TXT 42b34b6b-fe39-4af9-949c-579faeb3f234 "Perf Spike: Results (Python 3.14)": `docs/txt/en/42/42b34b6b-fe39-4af9-949c-579faeb3f234-perf-spike-results-python-3-14.md`, 559 020 bytes; from `spike/perf/results/python/RESULTS.md`.
- Body layout: the H1 (the TXT title), an HTML comment that states the mechanical changes, a provenance block (source path; the annotated tag `spike-perf-results` as the authoritative reference, because the TXTs are stored in the commit the tag will point to; the source is unchanged against the parent commit f941ac81; the generator; the owning features; the archive branch `archive/spike-perf-raw`, commit c17cc304; the TXT references in tag form), a begin marker, then the report verbatim from line 2 of the source file. Mechanical changes: RESULTS TXTs: the report's H1 is replaced by the TXT title (the original H1 is quoted in the comment), and a `## Updates` section with one "Created" entry is appended. Comparison TXT: none besides the provenance block; its H1 and its own `## Updates` section are the source's.
- Byte check (scratch script, stored file against source): for all four TXTs the text after the begin marker equals the source file from line 2 on byte for byte (for the RESULTS TXTs up to the appended `## Updates` section of 371 bytes); every stored body equals the submitted body (no reformatting by the tools).
- References (`list_references`, no errors): the comparison TXT names the three RESULTS TXTs, TXT e552cecc-c71f-431c-b577-4a76514a48a0 and FEAT feat-4-spike-cmp (plus FEAT feat-1-spike-cs, feat-2-spike-py, feat-3-spike-base and feat-5-spike-dgx2 from the report text); each RESULTS TXT names the comparison TXT, its owning features and FEAT feat-4-spike-cmp.
- Checks: `validate(type="txt")` valid for all four bodies (before create and before update); `get_txt` and `parse_txt` parse all four; `specmgr lint` on the four TXTs and this plan: 5 linted, 0 failed; `make_comparison.py --check`, `python/make_results.py --check`, `dotnet/results_report.py --check` and `scripts/make_results.py --check` pass.
- Open in Task 120.140 (after the owner's OK): create and push the tag, and push the branch. Command (run on the commit that holds the TXTs, the HEAD of `feat-4-spike-cmp` after the Task 120.140 commit):

```bash
git tag -a spike-perf-results feat-4-spike-cmp -m "Perf spike results (FEAT feat-4-spike-cmp, REQ-008): comparison TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d; RESULTS TXTs b24ac8ee-ed13-4d39-b455-eb4880ed8e4f (shared), ee74c211-60b0-43e3-9640-cb034b488cb3 (C#), 42b34b6b-fe39-4af9-949c-579faeb3f234 (Python); raw data outside git: archive/spike-perf-raw c17cc304"
git push origin feat-4-spike-cmp
git push origin spike-perf-results
```

#### 2026-12-20 17:09:00.000+01:00 - Raw data archived on `archive/spike-perf-raw` (Task 120.135)

- Inventory (read-only, 2026-12-20): plain `ssh … du/ls` instead of `remote_run.py exec`, because `exec` would first create a checkout on each host. `jsys0`, `jsys1` (`/work/graphmgr-spike-data`) and `dgx2` each hold about 22 GB: the 24 datasets and about 150 MB of prepared caches, all reproducible. No job log existed only on a remote host. Copied for the archive: `tmp/gen-dgx2/` from `dgx2` (232 KB) and `tmp/remote-run-20261214T063324Z-jsys0-py-probe-write/` from `jsys0` (28 KB).
- Staging: the nine `nxt` folders `~/graphmgr-spike-data/tmp/{feat1-gate-120,feat1-gate-130,feat1-gate-140,feat1-gate-145,feat1-p150,feat1-p150-nxt-logs,feat2-p150,feat5-170,feat5-180}` plus the two remote folders; `smoke-probe-results.tgz` of FEAT feat-2-spike-py unpacked (raw files only). Left out: `feat1-gate-145/data/sqlite-cache/` (29 MB of reproducible SQLite caches) and a `.ruff_cache/`.
- Scan for sensitive content (tokens, keys, passwords, e-mail addresses, the owner's name or domain, private IP addresses, internal host names, home paths): one finding, a public IP address of an ssh target in three Python job logs, replaced by `<redacted-host>` with the owner's OK; a binary-inclusive re-check found no occurrence left. Home paths are `/home/user` and one `/home/ubuntu` toolchain path.
- Published: orphan branch `archive/spike-perf-raw`, commit c17cc304, 58 395 files (430 MB raw) including a README (contents per folder, source feature, exclusions, redaction); no history in common with `dev`. Built in a separate git worktree, which was removed afterwards.
- ACC-003 ticked (owner OK). Host-side data (datasets, caches, checkouts, toolchains, virtual environments, scratch) on the four hosts and `tmp/` on `nxt` stay for Task 140.100.

#### 2026-12-20 16:50:00.000+01:00 - Phase 120 part 2: owner review, target host run and raw-data decision recorded and applied

- Task 120.120 (owner review) and Task 120.130 (as amended: no single target host run) are done; the decisions are in Decisions Made of 2026-12-20 16:50. Task 120.135: the decision is recorded (orphan branch `archive/spike-perf-raw`); the inventory, the scan, the owner's OK and the push are open. Task 120.140 is open.
- Plan amended by owner decision: Overview, Scope "Included", Design Notes "Decision method" (the owner no longer chooses one target host run; the method itself, per host run without an overall verdict, is unchanged), REQ-004, ACC-004, REQ-006 (the orphan branch instead of "for example as a release asset or a committed archive"), Tasks 120.130 and 120.135 (wording); Design Notes "Comparison layout" (section 1 holds the decisions, section 3.1 split per size, new section 5.5, the shard-saturation model of section 5.4, the "Owner decision" subsection per question, register U5); Expected DECs (carry-forward column for D1, D2/D5 and D4).
- `comparison-prose.md`: section 1 rewritten as the owner's decisions per host run (1.6 lists the resolved owner inputs); an "Owner decision" subsection after the unchanged recommendation of each question (D2 option B with its evaluation from the measured parts; D3; D4 design points and U5; D5 with the two validation policies; D6 corrected); register U5 in 6.0 and the note on Python's ratio-10 fails; new section 5.5 "Expected performance and hardware requirements" (inferred sizing guidance); three items in section 8; an Updates entry.
- `make_comparison.py`: section 5.4 replaced by the shard-saturation model (`changed_shards`, `GitModel`; expected changed shards per kind `S * (1 - exp(-n_k / S))`, fit through the points at 1 and 10 000 changes, volume at each T7 limit by bisection, worst case at all shards changed) with a summary, a check table and a model table; new generated blocks `sizing` (5.5), `u5` (6.0), `d2b` (6.2) and `d5o` (6.5). Self-check extended: per cell and part the model reproduces the 10 000 point, lies within 0.06 of the T7 limit of the measured 100 point (largest deviation 0.053, s1m width 2), has a positive cost per shard, and the expected shard counts lie in their bounds (90 more checked rows: 260 summary rows in total). Spot check outside the generator (datasets on nxt, not committed): the actual lists `m7-10000.jsonl` of `s12m-r5-c3`, `s12m-r10-c3` and `s12m-r3-c3` touch 4 921, 4 483 and 5 268 distinct shards against 4 930, 4 466 and 5 311 expected.
- `comparison.md` regenerated: 846 049 bytes; `--check` exits 0; two runs byte-identical; the body passes `validate(type="txt")` over the scripted stdio MCP route (20.1 s).
- Figures of the owner's instructions that the tables make more precise (the tables win): the C# objects at s12m need 3.4 to 7.0 GiB (not about 4 to 6), objects plus index up to 11.9 to 13.0 GiB (not about 12); the s12m typical write at width 2 is 7 to 11 times slower (not about 8); (c) `cs sqlite-mem` T5: 1.58 to 3.08 is the worst value / limit over both sizes (1.58 is `dgx2` at s1m), at s12m alone 1.83 to 3.08 with 11 of 15 cells failing; T2 (b) `cs par+sqlite-mem` at s12m width 3: 0.68 to 0.75 over the ratios (0.70 to 0.75 as worst per host run); objects from the cache 1.45 to 6.07 times slower than `cs par` (not 2 to 4); U5 at s1m: absolute values small, but the C# / Python p99 factor (16 to 34) is as large as at s12m.
- No results, RESULTS.md, report generator or shared file of RM 16 changed; no remote host was contacted and nothing was measured.

#### 2026-12-20 15:35:00.000+01:00 - Phase 120 part 1: P2 dry run, comparison generated, recommendations drafted

- Proposal P2 (can the specmgr route store a TXT body of about 0.5 MB): **passed, no split needed.** Route: the configured specmgr MCP server (`uvx --from 'biz-dfch-specmgr[mcp, similarity]' specmgr mcp`), driven over stdio JSON-RPC by a scratch script outside the repository. An agent cannot pass a body of this size as one tool-call argument (the limit is the agent's output, not specmgr), so Task 120.140 has to drive the server (or the specmgr library) from a script the same way.
  - Body: `results/python/RESULTS.md` (557 113 bytes) wrapped as a TXT body of 557 377 bytes. `validate(type="txt")`: valid, 5.7 to 7.8 s.
  - `create_txt` of the scratch TXT "P2 Scratch Size Test (delete me)": 12.2 s, file of 557 569 bytes; `get_txt` (2.3 s) and `parse_txt` (7.4 s) parse it; `delete`: 0.35 s. Afterwards `git status` was clean; the empty shard directory `docs/txt/en/6b/` that the delete left was removed by hand.
  - No size limit was hit. The final comparison body (810 212 bytes) also passes `validate(type="txt")` over the same route (17.6 s).
- Task 120.100: new read-only generator `.specmgr/feat/feat-4-spike-cmp/make_comparison.py` (standard library; imports the three report generators read-only for their verdict engines and formatters). It writes `comparison.md` (810 212 bytes, the TXT body of Task 120.140) from the records, `completeness.md` and the prose source `comparison-prose.md`. Run: `python3 -I .specmgr/feat/feat-4-spike-cmp/make_comparison.py` (about 15 s; `--check` exits 1 if `comparison.md` is stale).
  - Tables: summary per host run; sources and completeness (embeds `completeness.md`, gap table: no gap); verdict overview (per threshold, model and size; pass / fail over the ratios, worst value / limit, `~` count) and detail (per threshold, model and host run; `verdict value (margin; value / limit)` with `~`); T7; every RM 13 cell per measurement and host run, M3 with p50 next to p99 at both widths; scaling and `nxt-w8` / `nxt` factor tables with `load1` and batch spans; D4 combined latency (sums of p50 and of p99, labelled as an approximation) and watcher staleness; D6 measured points with the change volume at which the T7 limits would be reached (interpolation, `extrap.` beyond 10 000 changes); evidence tables per question; caveat tables (SQLite versions, memory per entity and s12m PSS peaks, `load1` per host run).
  - Self-check (fails loudly, nothing written): all 6 720 verdict cells equal the verdict engines of `dotnet/results_report.py` and `python/make_results.py`; all 170 summary rows (section 5 of the C# and Python RESULTS.md, the T7 table of the shared RESULTS.md) equal the counts, worst values and T7 values computed here; no RM 13 cell without a value; `entities` equal over all jobs of a dataset. A tampered verdict was caught in a negative test.
  - Size: 810 KB against the estimate of about 500 KB. The verdict detail is 231 KB as estimated; the measurement tables are about 400 KB because the other required metrics (phases, `load_phase`, `visited_sum`, counts) got second tables. This is below the 924 KB test TXT of Design Notes "Size and split".
- Task 120.110: the prose is in `comparison-prose.md` (placeholders `{{gen:<key>}}` for the generated blocks). Per question D1 to D6: evidence, non-performance criteria, options with pros and cons, unexplained findings (register U1 to U4 in section 6.0), not covered, one recommendation per host run (D6: feasibility). Caveats section 7 and "not covered" section 8 follow the layout. Draft recommendations, the same on all five host runs unless noted:
  - D1: C# on the measured criteria (Python fails T5 at ratio 10 on every host run and T4 at s12m ratio 10 on four of five; the free-threaded variants fail T2 at s12m); the owner's preference is an open owner input.
  - D2: model (a) objects only (on `jsys1` it rests partly on U1).
  - D3: 3 characters, together with the D4 recommendation (T3 fails at width 2 at s12m; the T6 fail at width 3 is removed by D4).
  - D4: throttled stat sweep plus watcher.
  - D5: model (a): full rebuild with the parallel loader (`cs par`, `py cpython-pp`); validation on write and for changed shards.
  - D6: feasible with limits on every host run. T7 passes with value / limit at most 0.117; at s12m, stable states of more than about 7 300 (`nxt`), 7 400 (`nxt-w8`), 8 800 (`jsys0`), 11 800 (`jsys1`, extrapolated) and 12 500 (`dgx2`, extrapolated) changes would exceed the T7 times.
- No results, RESULTS.md, report generator or shared file of RM 16 changed. `python/make_results.py --check` and `dotnet/results_report.py --check` pass; `scripts/make_results.py --check` passes with the `sys.path` wrapper (under `-I` it cannot import `common`).
- Noticed, not changed (for the orchestrator and the owner review):
  - When PR #21 (P1) is merged, the last commit of `python/make_results.py` changes, and so does section 2 of the comparison. Run `make_comparison.py --check` and regenerate before Task 120.140.
  - Python's M5 query fails at ratio 10 (T4, T5) are treated as a steady cost difference (inferred), not as an unexplained finding: the Python p99 is several times the C# p99 at every size. The owner review may want this listed in the register.
  - The verdict overview is split per size (10 value columns: host run × width) to stay readable; the layout asked for host run × size × width columns in one table.
  - The D6 volume column applies the T7 limits to volumes other than 100 changes; it is information for the owner input, not a verdict.

#### 2026-12-20 14:40:00.000+01:00 - Phase 110: consolidation and completeness check, no rerun needed

- Task 100.110: the owner approved the refinement on 2026-12-20 (Decisions Made).
- Task 110.100: new read-only tool `.specmgr/feat/feat-4-spike-cmp/check_completeness.py` (standard library; `check_results.py` needs `jsonschema`). It runs the REQ-001 tools and writes the committed report `.specmgr/feat/feat-4-spike-cmp/completeness.md`, which Phase 120 takes into section 2 of the comparison. Run: `python3 -I .specmgr/feat/feat-4-spike-cmp/check_completeness.py > .specmgr/feat/feat-4-spike-cmp/completeness.md` from the repository root (about 2 minutes, output deterministic). The tools need `spike/perf/scripts` on `sys.path`, which `-I` drops, so the wrapper runs each one through `runpy` with that path added. The existing tools cover RM 13 completely (`check_m7_shared.py` checks every host run), so the new tool only splits the counts per host run and adds what the others do not report.
  - Record validation (`spike/perf/scripts/check_results.py spike/perf/results`): 152 files, 316 555 records, 0 problems.
  - Completeness per host run (`nxt`, `nxt-w8`, `jsys0`, `jsys1`, `dgx2`, each the same): `csharp` 4 074 of 4 074 cells (`dotnet/batches/check_matrix.py results --host-runs`), `python` 5 748 of 5 748 cells (`python/batches/check_matrix.py results --host-runs`), `shared` M7 444 of 444 cells (`check_m7_shared.py`). In total: 20 370, 28 740 and 2 220 cells, 0 incomplete, 0 `params` problems. All tools exit 0.
  - Records that are not `ok`: none in M1 to M7. The 65 records that are not `ok` (25 `failed`, 37 `skipped`, 3 `stopped`) are all M0 infrastructure tests of FEAT feat-3-spike-base in `results/shared/nxt/` (launcher and system-memory tests), listed with their reasons.
  - Records outside the matrix (information, not counted): C# M1b `convert_sum` (optional metric; 3 240), M6d `sqlite-file` cold `file_size` (540 per language), M0 (205).
  - M2 grouping: no RM 13 configuration and size has records in more than one batch, whether M2 is its own configuration or folded into M1. No record is superseded, so the difference changes no counted value today.
  - `bench_commit` per language and host run is listed for section 2 of the comparison.
- Task 110.105: the owner's decisions on issue #11, issue #17 and the M2 grouping are recorded (Decisions Made).
- Task 110.110: no rerun needed (no gap; issue #11 needs no rerun under Task 110.105). No results, RESULTS.md, generator or owning feature changed.
- Proposal P1 (the stale "4 host runs / 12 cells" sentence in `results/python/RESULTS.md` section 5) is fixed by the orchestrator in PR #21 (branch `fix-py-results-summary-counts`, not yet merged into `dev`). This feature does not change those files.

#### 2026-12-20 14:25:00.000+01:00 - Phase 100: branch created, presentation refined (Task 100.110)

- Task 100.100: branch `feat-4-spike-cmp` created from `dev` at b8c69d4, which contains merge commit 1249029 (PR #16).
- Task 100.110: this plan was refined against `spike/perf/README.md` (RM 12.1 and 13 to 16), the three RESULTS.md reports with `dgx2` and TXT e552cecc-c71f-431c-b577-4a76514a48a0, for presentation and added context only. Design Notes gain "Comparison layout":
  - generation of all tables by a feat-4 script, medians with a borderline marker;
  - tables only, no charts (SVG documents only on the owner's request);
  - the order of the sections and the table layout per question and host run;
  - the depth of analysis per question;
  - a register of unexplained findings;
  - the form of the caveats and "not covered" items;
  - the size and split rule.
- Unchanged: the decision method, the thresholds, the verdicts, the REQs and the ACCs.
- Task 100.110 stays open until the owner has reviewed this refinement.

#### 2026-12-20 13:40:00.000+01:00 - Revised after third refinement review

Applied the findings of the third refinement review (against TXT e552cecc-c71f-431c-b577-4a76514a48a0 and the merged `dgx2` results), on the owner's instruction:

- Errors: Blockers ticked with evidence; Current Status rewritten; Task 100.100 waits for FEAT feat-5-spike-dgx2 and branches from `origin/dev` at or after 1249029; REQ-001 and REQ-008 name FEAT feat-5-spike-dgx2 (issue #17 G3).
- Gaps:
  - The handoff TXT is in Depends On and Inputs.
  - REQ-002 adds M3 p50 next to p99 (context only) and a caveats section (Python timings, unfixed C# review findings, memory, issue #11, background load).
  - REQ-003 adds the rule for unexplained findings.
  - Task 110.105 adds decisions on issue #11, issue #17 and the M2 grouping.
  - REQ-009 binds reruns to TSK f4c94fce R1 to R10 and states the `dgx2` ownership.
  - REQ-001 names the completeness tools.
  - REQ-006 and Task 120.135 add the raw data outside git, and REQ-006 adds the host data.
  - The carry-forward lists are extended.
- Discrepancies:
  - The Overview names FEAT feat-5-spike-dgx2.
  - ACC-002 is phrased against the RM 13 matrix and the RM 14 verdicts.
  - REQ-006 allows the AGENTS.md pointer change.
  - REQ-008 and Inputs state the three RESULTS.md files.
  - REQ-009 covers the commit descriptions of the generators.
  - REQ-001 lists out-of-matrix records for information.
  - REQ-003 allows extra variants as deployment settings.
- Improvements:
  - Inputs list the full evidence set.
  - REQ-007 names the transitively affected REQ and RSK documents.
  - REQ-002 states the T7 margin.
  - Task 140.115 closes the coordination documents.
  - Task 100.110 is widened without changing the verdict method.
  - REQ-003 adds the T6 split and M7 `gc` to "not covered".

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

#### 2026-12-22 18:37:18.000+01:00 - New DECs accepted, spike DECs refreshed, GOL 1585066f rewritten, RSK 8401d706 split (owner decisions; Phase 135)

The owner decided on 2026-12-22:

1. Accept DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d (Type Definitions: JSON Schema or C# Class per Type, Never Both) and DEC ad34e8d1-ba76-4176-affc-31f843d94961 (Write Concurrency: Single Writer); status `draft` → `proposed` → `accepted`, each with an `## Updates` entry.
2. Stale REQ references in the four accepted spike DECs, option A: one `## Updates` entry each in DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f, stating that the REQs they list under `### Requirements` and name in `### Consequences` as "need rewriting in the follow-up feature" were rewritten or superseded in Phase 135 on 2026-12-21, with the outcome per REQ; nothing else in these bodies changes.
3. GOL 1585066f-9fc7-44bb-a3be-3c5e6cf91cde, option A (scope widened to this one GOL): rewritten in place as "Keep Graph Data Precisely Trackable in Version Control": one deterministic line of plain text per entity in a shard file; GraphMgr runs no git and git is optional (REQ 18ddd689-0fac-49dc-acac-1e46bbb31c37, DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f); the data directory is the single source of truth, the in-memory graph and the optional SQL index are derived; priority stays 10. Scope and REQ-007 amended; the other GOLs stay out of scope.
4. RSK 8401d706-a3dd-4205-9675-f73daec6d144, option B (split): refocused on the full rebuild only, retitled "Cold-Start Degradation from Full Rebuild", residual Probability 1, Impact 2, closed (measured: ready at s12m in 8 to 25 s, 0.13 to 0.41 of the T1 limit; P-a up to 0.90 on `jsys1`; SQL fill 49 to 74 s after ready; TXT 477c41a8-79fb-4fb5-8334-fbe3e7ea702d sections 5.5 and 6.5). The cold-start cost of re-embedding is the new RSK 37596920-945b-46e1-a92b-6dad019d6c15 "Cold-Start Cost of Re-Embedding" (open; initial Probability 4, Impact 3; strategy reduce; residual Probability 2, Impact 2): the embedding design DEC must choose a persisted embedding cache keyed by content hash (the documented exception to "persist nothing") or a background build after ready; the estimate of hours at 12 million entities is inferred, not measured. REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f links the new RSK.
5. REQ-012 and ACC-011 now cover five RSKs (the four existing RSKs, among them the refocused RSK 8401d706, plus the new RSK 37596920).

#### 2026-12-21 15:58:54.000+01:00 - REQ walkthrough: outcome of every REQ, new REQs and two new DECs (owner decisions; Task 135.100, REQ-010)

The owner reviewed all 20 REQs in `docs/req/` on 2026-12-21, one at a time, against the accepted DECs. Outcomes (reason and deciding DEC; each is also recorded in the REQ's `## Notes`):

- Kept, statement unchanged (description and links fixed):
  - REQ c7f59a15-31f8-4f10-adc4-becd73deb675 Referential Integrity at Edge Write Time: links to the new Cascade Delete and Edge Type Endpoint Constraints REQs (DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b).
  - REQ 7875b04d-3141-4c52-a613-78c4dcf952ed Type Extension without Code Deployment: JSON types become in-memory generated classes; link to the new Type Definitions DEC.
  - REQ 2fdb2f37-bba8-479a-9bbb-50a2127e7132 Tolerance of Out-of-Band Manual Edits and Git Operations: "the API commits on every write it makes" removed; GraphMgr never runs git and git is optional (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f, DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 instead of the superseded DEC 3cccd4cb).
  - REQ 96bbe6fb-e360-4a74-8dc4-2561aa2cd6c5 Git-Independent Change-Detection Basis: racy-mtime rule (a file whose mtime lies within the filesystem's timestamp resolution of the last scan is hashed even if mtime and size match), platform-neutral, xxHash family in .NET `System.IO.Hashing` (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 instead of DEC 3cccd4cb).
- Rewritten (new statement, same id):
  - REQ 36c8e9c5-d0dc-4693-a3ec-41edc2811393, now "REST and MCP as Thin Wrappers", lower priority: may live in another repository; "ABI" replaced by "core library (.NET API)"; a native C-callable interface is an open question (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9, DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff).
  - REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 Node: a typed entity with the optional core attribute `attachments`, a list of absolute URIs (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
  - REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 Edge: a typed entity with src, dst and directed; src and dst immutable (DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b, DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
  - REQ 06f32855-c050-4fcd-8538-a3550ccff070 Full Rebuild: objects and manifest before ready, the optional SQL index after ready; embeddings removed; validation policy moved to its own REQ (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
  - REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7 Detection of Out-of-Band Changes: regardless of version-control state; reload of the affected shard into the graph and the optional index within the throttle interval (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
  - REQ d20e1a61-7dad-4978-812b-53f35287acf4, now "Per-Line Parse and Validation Failure Isolation": invalid lines excluded and reported, shard read-only until fixed; under P-c an entity can be excluded after ready (accepted); merge-conflict markers are invalid lines (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
  - REQ fd11706d-0152-4319-aa9c-d9bb6935abed, now "Change Detection through Two Directory Watches and a Throttled Sweep": full sweep on overflow or error, own writes ignored; debounce 100 to 300 ms; one sweep for bulk changes; a sweep costs about 2.5 to 5.9 ms at width 3 (DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5).
  - REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86, now "Deterministic Plain-Text Storage of All Entities": one line of UTF-8 JSON, deterministic, byte-identical rewrite; `.gitattributes` entry `*.jsonl text eol=lf` documented only, GraphMgr does not write it; attachments not in shards (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
  - REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, now "Single Writer Lock": one in-process write lock for all writes including every step of a cascade delete; lock-free reads; type-level locking is wrong because a shard holds many types (new Write Concurrency DEC).
  - REQ 64d52fab-3260-4d96-aefe-a2e2aa4ad11f Similarity Search, lower priority: local model, optional type filter; storage, rebuild or caching and ONNX Runtime vs Python sidecar open for a later embedding DEC; re-embedding 12 million entities at start would take hours (inferred, not measured) (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
- Superseded (status `superseded`; two-way links in `### Requirements`):
  - REQ 427c23c8-e353-43f2-bb06-b361de9e1e1d Immutability of Edge Type and REQ aa717653-f7a0-49cb-a992-051fd93f3ac3 In-Place Update of Non-Type Edge Attributes, by the new Typed Entity REQ.
  - REQ 41498f3b-3061-43d1-b910-44cc5d859409 Node Folder Layout with Attachments and REQ e40ca5ca-23be-4d13-b0dc-2012548312b5 Edge File Layout Sharded by Own Id, by the new Sharded JSONL Storage Layout REQ (the attachment part of 41498f3b by the new Attachments by URI REQ) (DEC 0256d6fe-e130-4d77-a48c-2201ef13b856).
  - REQ 4d76e656-e36b-4b3a-9ce6-bc016f5f2f0f Multi-Hop Query via Derived SQLite Index, by the new Multi-Hop Traversal REQ and the new Optional Read-Only SQL Query Index REQ (DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).
  - REQ d851888c-2f99-4f84-b0b9-f9de01b55c9b One Git Commit per API Write, by the new Operation Without Git REQ (DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f).
- New REQs (16): Core Library as the Single Implementation; Typed Entity; Cascade Delete; Edge Type Endpoint Constraints; C# Types; Classes from JSON Schema; Type Discovery; Validation Policy; Operation Without Git; Supported Platforms: Linux; Supported Platforms: Windows and macOS; No Lost Updates on Shard Rewrite; Sharded JSONL Storage Layout; Attachments by URI; Multi-Hop Traversal on the In-Memory Graph; Optional Read-Only SQL Query Index (ids in the Updates entry of 2026-12-21 15:58).
- New DECs (drafts, to be accepted by the owner): "Type Definitions: JSON Schema or C# Class per Type, Never Both" (refines DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: "data-driven, not code-driven" becomes "either, per type") and "Write Concurrency: Single Writer" (corrects the carried-forward type-level write lock of DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9).

Owner notes recorded with the outcomes:

- Only the core library is built in this repository for now; REST and MCP may live elsewhere.
- Cascade delete: a crash mid-delete can leave a node with fewer edges; accepted risk; edges go first, so no dangling edges.
- Type definitions: JSON Schema to class (Reflection.Emit), not C# to JSON; JSON Schema or C# class per type, never both; same name both ways is a start-up error; no Native AOT.
- K1: name is required for nodes and edges; description is optional for both. A type change is delete plus create.
- K2: Windows and macOS are a separate REQ from Linux, both with "shall"; case-insensitive filesystems are the reason ids are lowercase.
- K4: JSON edge types declare `allowedSrcTypes` and `allowedDstTypes` in an envelope around the JSON Schema; C# types use attributes.
- `.gitattributes` is documented only; GraphMgr never writes it and never runs git.
- Attachments are absolute URIs resolved by storage providers; nodes only; attachments on node delete open for the storage-provider DEC.
- REQ d851888c is superseded (not rejected).

#### 2026-12-21 09:50:00.000+01:00 - Scope extension: specification cleanup in this feature (owner decision; REQ-010 to REQ-012, Phase 135)

The owner decided on 2026-12-21 that the specification cleanup is done **in this feature**, not in a follow-up feature:

- First the REQs are re-examined one by one with the owner (keep, change, or reject/supersede), with the reason and the deciding DEC recorded (REQ-010).
- Then the VCRs follow the REQ outcomes: deleted when their REQ is rejected or superseded, updated when it changes, created for new REQs (REQ-011).
- Then the RSKs' residual assessment, strategy, mitigation and status are updated from the DEC outcomes and the spike figures (REQ-012).
- UCs, GOLs, the PRB, the QA, the diagrams and AGENTS.md stay as they are for now (except the REQ-006 pointer change), unless the owner decides otherwise during the walkthrough. REQ-007 now lists only these remaining documents plus the outcome of REQ-010 to REQ-012.

Applied to the plan: Scope (REQ, VCR and RSK updates moved to Included), REQ-007 adjusted, REQ-010 to REQ-012 and ACC-009 to ACC-011 added, new Phase 135 "Specification Cleanup" (Tasks 135.100 to 135.130) between Phase 130 and Phase 140, Blocks adjusted.

#### 2026-12-21 09:50:00.000+01:00 - DEC 2c4a32c5 kept (owner decision, option A; Task 130.110)

The owner decided on 2026-12-21 to keep DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b accepted with its body unchanged except a new `## Updates` entry, which states: (a) its driver "every node and edge its own file" is replaced by "one line per entity in sharded plain-text files", referencing DEC 0256d6fe-e130-4d77-a48c-2201ef13b856; (b) the decision itself (bespoke system, first-class edges, data-driven JSON Schema type schemas) still holds; with D1 (DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff, C#) the schemas are validated with JsonSchema.Net, and the rejected alternative "code-driven Pydantic models" is Python-specific context only. The owner considered splitting the DEC into three DECs (build vs adopt, first-class edges, data-driven schemas) or retitling it, and chose to keep it as it is.

#### 2026-12-21 09:50:00.000+01:00 - Supersession of the old DECs (Task 130.110, owner decision)

The owner decided on 2026-12-21 to accept the five new DECs and to supersede the three old DECs as REQ-005 specifies: DEC a6235507-22fa-4aed-a45e-d9707c0f13bd by DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (D3); DEC 4a3b078a-852c-4a4e-87b5-816e17dd0a44 by DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (D2/D5) and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (D6) together; DEC 3cccd4cb-f488-4a6f-8005-f38d2b5e92ef by DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (D4). The links go both ways in `## Related Artifacts` `### Decisions`, and each old and new DEC has an `## Updates` entry.

#### 2026-12-21 09:50:00.000+01:00 - The five DECs accepted (Task 130.105, owner decision)

The owner reviewed and accepted on 2026-12-21 the five new DECs: DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff (D1 language), DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9 (D2/D5), DEC 0256d6fe-e130-4d77-a48c-2201ef13b856 (D3 storage layout), DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5 (D4 change detection) and DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f (D6 git workflow). The owner also accepted "OK for now" the six points flagged at Task 130.100:

1. The links from the new DECs to the old DECs were already present in the drafts.
2. The open question "where embeddings live when the index is switched off" (DEC d44f7a55) stays open.
3. The type-level write lock is carried forward; finer locking is an open question.
4. The old sentence "SQLite is the query engine…" of DEC 4a3b078a is quoted in full with a note.
5. `par-sgc` is the deployment setting on "many-core hosts", including `dgx2`.
6. The DEC file names stay as written by the tool (`<uuid>-<slug>.md`, without the `dec-` prefix of the four older DECs); the naming statement in AGENTS.md is to be revisited, and is added to the REQ-007 list.

#### 2026-12-20 21:47:00.000+01:00 - Tag `spike-perf-results` (owner OK)

The owner approved on 2026-12-20 creating the annotated tag `spike-perf-results` on commit 83f1e28b and pushing it together with the branch `feat-4-spike-cmp` (REQ-008). The feature branch is to be merged into `dev` with a merge commit (not a squash), so that the tagged commit stays reachable from `dev`.

#### 2026-12-20 17:09:00.000+01:00 - Raw-data archive published; ACC-003 met (owner OK)

The owner approved on 2026-12-20, after seeing the inventory and the scan results, the redaction of one public IP address in three Python job logs and the push of the orphan branch `archive/spike-perf-raw` (Task 120.135). The owner also confirmed that ACC-003 is met: the comparison answers D1 to D6 per host run and the owner reviewed it item by item (Decisions Made of 2026-12-20 16:50).

#### 2026-12-20 16:50:00.000+01:00 - Raw data outside git (Task 120.135, owner decision; not yet carried out)

The owner decided on 2026-12-20 (REQ-006 amended accordingly):

- The raw data outside git is archived on an **orphan branch `archive/spike-perf-raw`**: the raw files (not a tarball), plus a README that names the tag `spike-perf-results`, its commit, and what each folder contains.
- Sources on nxt: `~/graphmgr-spike-data/tmp/{feat1-gate-120,feat1-gate-130,feat1-gate-140,feat1-gate-145,feat1-p150,feat1-p150-nxt-logs,feat2-p150,feat5-170,feat5-180}` (about 330 MB raw, about 29 MB gzip).
- Before the push: a read-only inventory of `jsys0`, `jsys1` and `dgx2` (through `remote_run.py exec --lock-wait 0`, `du` and `ls` only), which adds anything not already on nxt (for example job logs that were not fetched, and `tmp/gen-dgx2/`); a scan for sensitive content (user names, home paths, internal addresses, tokens); and the owner's OK. The branch is pushed only after that OK.
- Reasons: portable with any git mirror (for example Forgejo), independent of the hosting product, browsable. Cost: a default clone fetches the branch (about 30 MB more).
- The host-side datasets, checkouts, toolchains, virtual environments and scratch data on all four hosts, and `tmp/` on nxt, are cleanup for Task 140.100, per host with the owner's go-ahead; the datasets can be regenerated from the seed and the committed hashes.

Task 120.135 stays open until the inventory, the scan, the owner's OK and the push are done (orchestrator with the owner).

#### 2026-12-20 16:50:00.000+01:00 - No single target host run (Task 120.130, owner decision; REQ-004 amended)

The owner decided on 2026-12-20 that there is **no single target host run**. GraphMgr may run on all five measured host runs and on other systems. All five host runs are reference classes: each DEC states that its decision holds on all five host runs, and quotes the range over the host runs plus, where relevant, the weakest host run with its reason. This changes the plan's wording "the owner chooses the target host run" (Overview, Scope, Design Notes "Decision method", REQ-004, ACC-004 and Task 120.130 are amended). The decision method itself does not change: verdicts and recommendations stay per host run, each host run is its own deployment class, and there is no overall verdict across host runs. The comparison gains section 5.5 "Expected performance and hardware requirements" (sizing guidance, labelled inferred; systems unlike the five host runs are an extrapolation).

#### 2026-12-20 16:50:00.000+01:00 - Owner review of the comparison (Task 120.120)

The owner reviewed the comparison on 2026-12-20 and decided item by item (applied to `comparison-prose.md` and `make_comparison.py`; sections 1, 5.4, 5.5, 6.0 to 6.6 and 8 of `comparison.md`):

- **D1 language: C# / .NET 10** (the owner's preference, the open owner input). Load with `par`; `st` for single-threaded paths; `par-sgc` (server GC) as deployment setting on many-core hosts. Consequences: a second toolchain next to uv; the repository scaffold (Python, uv) is replaced in the follow-up feature; the carried-forward networkx layering becomes "a .NET graph library or own code" (open question); embeddings through ONNX Runtime or a Python sidecar (open question for the embedding design).
- **D2 model: option B** = model (a) objects plus an **optional, switchable, read-only SQLite `:memory:` query index**. Only the core library writes it (write order: validate, rewrite the shard, update the objects, update the SQL row; never SQL as write path, no triggers); it is filled in the background after ready (ready time as (a)); read-only is enforced on the query connection (`PRAGMA query_only`, plus an authorizer denying PRAGMA, ATTACH and writes if clients may send arbitrary SQL, through SQLitePCLRaw, to be verified at implementation; a progress handler or timeout against runaway queries). API queries run on the objects (T4, T5 as (a)); SQL serves ad-hoc queries. Evidence (C#): T1 as (a), because the fill runs after ready (the background fill as one sequence was not measured; SQL is available roughly T1 (b) minus T1 (a) after ready, for example 51 to 59 s on `nxt` at s12m, inferred); T2 = (b) `sqlite-mem` upper bound (`cs par+sqlite-mem` 0.68 to 0.75 of the limit at s12m, width 3), or (a) when switched off; T3 = M3 plus the M6w row update (passes at width 3 except `jsys1` s12m, U1). Rejected: (c) `sqlite-mem` only (fails T5 at s12m in 11 of 15 cells and T4 at s12m ratio 10; T1 fails at s12m in most cells; memory 0.38 to 0.40 of the limit, not below the objects), and SQL as write path with triggers (file I/O inside transactions, rollback inconsistency, a shard rewrite per row, bypasses validation, referential integrity and the single-write-path rule). Carry-forward: "SQLite rather than DuckDB" and sqlite-vec stay relevant; REQ 4d76e656 needs rewriting in the follow-up feature.
- **D3 shard width: 3 characters**, tied to D4 option B. At s12m the typical (p50) write at width 2 is already 7 to 11 times slower than at width 3 (C# RESULTS 6.7), so the decision does not rest on U1 alone; `jsys1` misses T3 at s12m at both widths (U1).
- **D4: option B** (throttled stat sweep plus watcher) with the design points: two non-recursive watchers (`nodes/`, `edges/`); debounce 100 to 300 ms (carried forward from DEC 3cccd4cb); stat before hash; reload only the changed shard and update that shard's SQL index rows; ignore own writes (for example by recorded stat values); a full sweep on watcher overflow or error and for bulk changes (for example `git pull`); the throttle interval is a setting (one sweep about 2.5 to 5.9 ms at width 3); failure isolation per line with read-only shard (S7). Option C (no runtime detection) rejected. **Register U5 added:** the C# single-shard reload at s12m is much slower than Python's (M4b on `nxt`, s12m, width 3: C# p50 20.1 to 42.6 ms, p99 284 to 412 ms; Python p50 0.991 to 2.41 ms, p99 16.10 to 19.46 ms; M4c `fsw` `notify_reload` p99 up to 879 ms at s12m over host runs and widths). It decides no verdict but bounds the staleness of external changes; hypotheses (labelled): GC pauses with about 12M live objects, or the index-entry rebuild; possible diagnostic follow-up (named, not decided): an M4b rerun with GC event counters or with `par-sgc`.
- **D5: full rebuild on every start, no cache, JsonSchema.Net.** The validation policy is a configuration setting with two implemented policies: **P-a** (validate all entities before ready) = default, and **P-c** (validate on write and on reload of changed shards, plus a full validation in the background after ready; shards that fail become read-only, S7). Evidence: the C# full parallel rebuild beats the objects-from-cache option on every host run (M6c-o 1.45 to 6.07 times slower than `cs par` per cell); M6c fails cold on `jsys1`; P-a costs M1b `cs par jsonschema-net`, 0.37 to 0.90 of the T1 limit at s12m (`jsys1` 0.90 is thin and warm-measured). "Rebuild everything, persist nothing" (DEC 4a3b078a) is carried forward as still valid. NJsonSchema remains an alternative that needs `par-sgc`.
- **D6: feasible with limits, without an assumed change volume** (the owner input is answered: no volume is assumed). Section 5.4 is corrected: the M7 changes are uniform over all entities without replacement (RM 6.4), so the git cost follows the number of changed shards, which saturates. The linear interpolation of the draft is replaced by a shard-saturation model (expected changed shards per kind `S * (1 - exp(-n_k / S))`, fitted per host run, size and ratio through the points at 1 and 10 000 changes; it reproduces the 100 point within 0.06 of the T7 limit). Result, inferred and information only: at s1m no volume reaches a T7 time; at s12m a T7 time is reached at about 5 300 to 7 000 changes (`nxt`), 5 400 to 7 000 (`nxt-w8`), 7 400 to 9 200 (`jsys0`), 16 800 to 20 900 (`jsys1`, extrapolated) and 20 600 to 28 900 (`dgx2`, extrapolated); every shard changed: `status` up to 7.4 to 11.9 s and `add` + `commit` up to 41.8 to 74.5 s. Mitigations named, not decided; not covered: `.git` growth over many stable states, `gc` at s12m, git at width 2 for s12m.
- **Register question:** Python's T4 and T5 fails at ratio 10 stay a steady cost difference (inferred), not in the register.
- **Layout deviations accepted:** the verdict overview is split per size; the D6 volume column is replaced by the shard-saturation model.

#### 2026-12-20 14:40:00.000+01:00 - Issue #11, issue #17 and the M2 grouping (Task 110.105, owner decision)

The owner decided on 2026-12-20, accepting the orchestrator's recommendations:

- Issue #11 (launcher cache copy): no fix and no rerun. The warm M6c and M6c-o values are reported as suspect in the caveats section of the comparison. T1 for the cache options is judged cache-cold (RM 14), so no verdict depends on warm M6c.
- Issue #17 (shared-script follow-ups): its fixes need to land only if a rerun becomes necessary. Otherwise they are not a prerequisite of this feature.
- M2 grouping of the newest-batch rule (`make_results.py` vs `check_matrix.py`, FEAT feat-2-spike-py unapplied finding D4): its effect is stated in the completeness section. It is resolved only if a rerun becomes necessary. The completeness check of Task 110.100 shows that it changes no counted value today.

#### 2026-12-20 14:40:00.000+01:00 - Comparison layout approved (Task 100.110, owner decision)

The owner approved on 2026-12-20 the Task 100.110 refinement (Design Notes "Comparison layout"). The layout stands as written. This includes two points: the `~` borderline mark is context only, and mixed verdicts across cells are weighed qualitatively, without an added rule. The decision method does not change.

#### 2026-12-20 13:40:00.000+01:00 - Third refinement review applied (owner instruction)

The owner instructed on 2026-12-20 to update this plan to fix all findings of the third refinement review, which approves the amendments of REQ-001 and REQ-008 asked for in issue #17 G3. Where a finding offered a choice, the plan takes the following defaults:

- An unexplained result that decides a verdict is reported as such, and a diagnostic run stays out of scope (REQ-003).
- Reruns follow TSK f4c94fce R1 to R10 through REQ-009; the TSK itself is not changed.
- Extra variants may be recommended as deployment settings (REQ-003).
- AGENTS.md gets only a pointer change if `spike/` goes (REQ-006).

The decisions on issue #11, issue #17, the M2 grouping, the raw data outside git and the host data stay open for the owner (Tasks 110.105, 120.135 and 140.100).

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
- [PR #16](https://github.com/dfch/biz.dfch.GraphMgr/pull/16): the `dgx2` results of FEAT feat-5-spike-dgx2 (merge commit 1249029).
- [Issue #11](https://github.com/dfch/biz.dfch.GraphMgr/issues/11), [Issue #17](https://github.com/dfch/biz.dfch.GraphMgr/issues/17): open shared-file follow-ups that affect reruns (Task 110.105).

### More Information

The design discussion of 2026-12-13 that led to the redesign covers: two components (node-edge manager and storage providers), sharded JSONL with 3-character shards, in-memory runtime model, check-before-read change detection, and commits at stable states. It is summarized in FEAT feat-3-spike-base and is recorded in the DECs of this feature. The list of affected documents (REQ-007) is added here in Task 140.110.
