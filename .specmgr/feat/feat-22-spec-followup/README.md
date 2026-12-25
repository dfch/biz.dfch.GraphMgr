---
classification: null
created: '2026-12-23T11:02:23.174+01:00'
id: feat-22-spec-followup
status: done
type: feat
updated: '2026-12-25T01:26:26.187+01:00'
version: 1.0.0
---

# Feature: Specification Follow-Up after the Perf Spike

## Plan

### Overview

FEAT feat-4-spike-cmp ([issue #4](https://github.com/dfch/biz.dfch.GraphMgr/issues/4)) decided the GraphMgr storage redesign with the perf spike and recorded it in the accepted DECs 1b5181b9, d44f7a55, 0256d6fe, 1aa08a7f, 9bfe464d, 39d5bf8d and ad34e8d1 (DEC 2c4a32c5 kept). It updated the REQs, VCRs, RSKs and GOL 1585066f, and left the other documents out of scope. Those documents still describe the old design (one file per entity, git commits by the API, SQLite and sqlite-vec as the query layer, recursive watch and poll, per-file failure isolation). TSK 066a53fa-5f53-4b60-9476-a990cf646b0d (GraphMgr Specification Follow-Up after the Perf Spike) lists 44 items. This feature ([issue #22](https://github.com/dfch/biz.dfch.GraphMgr/issues/22)) works through all of them, so that the specification is consistent with the accepted DECs before the implementation starts.

Item groups of TSK 066a53fa: U1 to U15 (use cases), G1 to G3 (goals), P1 and P2 (problem statement), Q1 (QA record), D1 to D5 (diagrams), A1 to A6 (AGENTS.md and README.md), L1 to L3 (link lines with old titles), S1 (file names with old slugs), W1 to W5 (stale wording in accepted DECs, low priority), O1 to O3 (other).

### Requirements

- REQ-001: Every item of TSK 066a53fa is resolved: changed as suggested, changed differently with a reason, or accepted unchanged with a reason. The outcome is noted on the item's line in the TSK and in this plan's `### Updates`; the TSK is set to `done` at close-out.
- REQ-002: specmgr documents are changed only with the specmgr MCP tools; every changed document passes `specmgr lint` and the specmgr `validate` tool. Superseded documents and `docs/history/` are not changed.
- REQ-003: The body of an accepted DEC stays as of acceptance. A correction to an accepted DEC (current titles in link lines, RSK outcomes, stale wording) is an `## Updates` entry, as in FEAT feat-4-spike-cmp.
- REQ-004: The five UCs (UC 98135519, UC 0b1ae5ce, UC 044b6e3d, UC 7f0637c2, UC 247fe425) are rewritten to the accepted DECs and the current REQs (U1 to U15): no API git commits, sharded JSONL, the core library (.NET API) as the single write path, the in-memory graph with the optional read-only SQL index, the single writer lock, the change detection of DEC 1aa08a7f with per-line failure isolation, JSON Schema or C# types, attachments by URI, and storage-neutral wording for embeddings until the embedding DEC exists. Open issues that are decided are closed; links point to current documents with current titles.
- REQ-005: The GOLs 0503a9d2, 86b457d9 and a72b270f and PRB e1dd6083 are aligned with the accepted DECs (G1 to G3, P1, P2). The problem statement itself (prior-art survey of 2026-10) stays.
- REQ-006: QA 797b22c3 is handled as the owner decides (Q1): the pending questions answered with a pointer to the deciding DEC or REQ, or the record marked as historical and superseded by the DECs; the open questions 4.0040, 6.0010, 7.0020 and 7.0030 are carried forward either way.
- REQ-007: The diagrams in `diagrams/` match the rewritten UCs (D1 to D5); renders are committed for every diagram that is kept, and AGENTS.md ("diagrams/") states what exists.
- REQ-008: AGENTS.md and README.md describe the accepted design (A1 to A6). The toolchain lines of A1 change finally when the .NET scaffold replaces the Python placeholder; that is the implementation feature's work, and this feature states the placeholder status.
- REQ-009: Link lines show current titles (L1 to L3), `spike/perf` references name the tag `spike-perf-results` (O1), and `first-conversation.md` is cited with its path `docs/history/` (O2). The file names with old slugs are renamed or accepted as the owner decides (S1).
- REQ-010: The items that need an owner decision are decided before the work that depends on them, and recorded in Decisions Made: the term "edge" versus "link" (O3), the QA (Q1), the slugs (S1), the DEC wording (W1 to W5), the diagram scope (D4, D5), and the UC open points that the DECs leave open (U11: RSK 8401d706 in UC 044b6e3d; U13: read consistency during a reload).
- REQ-011: (Added by owner decisions of 2026-12-24, review findings D4, S1 and E2; amended the same day by option B, G1, G2 and I1.) Edges whose node is missing, invalid or of a disallowed type are dangling edges, specified in their own REQ (REQ e3883e45) and verified by their own VCR (VCR 657d0942); invalid lines are local failures only (REQ d20e1a61, VCR 414c04ff); GraphMgr allocates ids outside read-only shards and ignores caller-supplied ids (REQ 0bdb2cfa, VCR 975c2f85; amended 2026-12-25, formerly in REQ 2026f706); all shard reloads and exclusions by background validation run under the single write lock (REQ 6d237d5a, VCR c1f00430), and the detection bound includes the wait for that lock (REQ 0acf8b18, VCR 7f0c025c). This is reflected in REQ 74be7451, REQ 8e0cf285, REQ c7f59a15, REQ dbf313a2 and VCR 5bd9544e, REQ 82eed120, GOL 0503a9d2, RSK 861a5931, RSK 6342b261, the UCs 0b1ae5ce, 247fe425, 7f0637c2 and 98135519, DEC 1aa08a7f and DEC ad34e8d1 (`## Updates` only) and AGENTS.md.

### Acceptance Criteria

- [x] ACC-001: All 44 items of TSK 066a53fa are ticked with their outcome, and the TSK is `done` (REQ-001). Met on 2026-12-23.
- [x] ACC-002: `specmgr lint` and `validate` pass on every document changed in this feature; no superseded document and nothing in `docs/history/` is changed (REQ-002). Met on 2026-12-23 (54 documents; the tools validate every write).
- [x] ACC-003: No accepted DEC has a body change outside `## Updates` and `## Related Artifacts` additions recorded in `## Updates` (REQ-003). Met on 2026-12-23: the six changed accepted DECs differ from `dev` only in `updated` and `## Updates`.
- [x] ACC-004: No UC, GOL or PRB names an API git commit, a node folder or per-entity file, sqlite-vec or SQLite as the query engine, networkx, the ABI, a recursive watch or poll, per-file isolation or a type-level lock as current design, and none links a superseded DEC or REQ as current (REQ-004, REQ-005). Met on 2026-12-23; remaining hits are the PRB's unchanged problem statement (prior-art survey) and the rewrite notes.
- [x] ACC-005: The QA is handled as decided (REQ-006). Met on 2026-12-23: marked historical; open questions in issues #26 to #29; three questions without an issue listed. Addendum (Decisions Made of 2026-12-23 20:28): 0.0060 and 0.0070 answered by the owner and recorded in the QA; 5.0060 (enforcement) is issue #31.
- [x] ACC-006: Every `diagrams/uc/*.puml` matches its UC, every kept diagram has a committed render, and AGENTS.md "diagrams/" is accurate (REQ-007). Met on 2026-12-23: generated from the rewritten UCs, rendered with PlantUML 1.2026.10.
- [x] ACC-007: AGENTS.md and README.md match the accepted DECs (REQ-008); a search for the old titles of L1 to L3 finds them only in superseded documents, the QA, `## Notes` and `## Updates` history, and DEC bodies as of acceptance (REQ-009). Met on 2026-12-23.
- [x] ACC-008: Every owner decision of REQ-010 is in Decisions Made. Met on 2026-12-23 (Decisions Made of 2026-12-23 13:15).
- [x] ACC-009: REQ e3883e45 (Dangling Edges) and VCR 657d0942 exist and pass lint; REQ d20e1a61 contains a single requirement for local failures; no current document makes an edge with a missing or disallowed endpoint an invalid line or lets it lock a shard, lets an API caller choose an id, or leaves shard reloads outside the single write lock; outside history entries, no current document describes the replaced cross-shard re-validation with locking (REQ-011). Met on 2026-12-24 (Phase 169; checked by search). Correction (fourth review E4): the search of Phase 169 covered only the edited documents and missed REQ dbf313a2, VCR 5bd9544e and VCR c1f00430; re-checked on 2026-12-25 by a search over all current documents (Task 161.170), met.

### Scope

#### Included

- All 44 items of TSK 066a53fa, including the owner decisions they need.
- AGENTS.md and README.md.
- Closing TSK 066a53fa and issue #22.

#### Explicitly Out Of Scope

- New decisions on the design (for example the search design of [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26), the watcher library, a .NET graph library); the documents name them as open.
- REQ, VCR and RSK content (done in FEAT feat-4-spike-cmp), except link lines with old titles (L1 to L3), `spike/perf` references (O1), `docs/history/` paths (O2), and the changes of REQ-011 (amended by owner decisions of 2026-12-24 and 2026-12-25: REQ d20e1a61, 0acf8b18, 2026f706, 6d237d5a, 74be7451, 8e0cf285, c7f59a15, dbf313a2, 82eed120, new REQ e3883e45 and 0bdb2cfa; VCR 414c04ff, ff131e0d, c1f00430, 7f0c025c, 5bd9544e, new VCR 657d0942 and 975c2f85; RSK 6342b261 and 861a5931; and the `## Notes` pointer in REQ 64d52fab).
- The .NET scaffold and the implementation of GraphMgr.
- Superseded documents and `docs/history/`.

### Dependencies

#### Depends On

- FEAT feat-4-spike-cmp (done): the accepted DECs and the updated REQs, VCRs and RSKs.

#### Blocks

- The implementation feature should start from the specification as aligned here (not a hard block).

### Design Notes

Order of work: the small, independent items first (Phase 110), then the owner decisions (Phase 120), because the term "edge" (O3) and the UC open points affect the UC rewrite. The UCs are rewritten before the GOLs, the PRB and the diagrams that depend on them; UC 247fe425 (Manage the GraphMgr Graph) last, because it summarizes the other four.

Conventions, carried over from FEAT feat-4-spike-cmp: accepted DECs keep their body as of acceptance and get `## Updates` entries; a REQ change is recorded in the REQ's `## Notes`; a superseded document keeps its text, including old titles; link lines use the form `<TYPE> <uuid>: <current title>`.

### Related Decisions

- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC 1b5181b9-4156-49a3-9b55-92d25b6348ff: Implementation Language: C# / .NET 10
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start: Objects with an Optional Read-Only SQLite Index, Full Rebuild on Every Start
- DEC 1aa08a7f-1dce-4b15-a1ba-ca2367ad2da5: Change Detection: Throttled Stat Sweep plus Filesystem Watcher, Failure Isolation per Line
- DEC 9bfe464d-7e78-42f9-8a59-c8467cfcb92f: Git Workflow: Commits at Stable States by the User, Feasible with Limits
- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer

### Task List

#### Phase 100: Preparation

- [x] Task 100.100: Create branch `feat-22-spec-followup` from `origin/dev` at a6d1d73b0 (PR #24) in the worktree `biz.dfch.GraphMgr.tree/feat-22-spec-followup`. Done on 2026-12-23.
- [x] Task 100.110: Write this plan. Done on 2026-12-23.

#### Phase 110: Small Items

- [x] Task 110.100: AGENTS.md (A1 to A5; the diagram statement of D4). Done on 2026-12-23 in commit 019680c2a.
- [x] Task 110.110: README.md (A6). Done on 2026-12-23.
- [x] Task 110.120: Current titles in link lines (L1 to L3): in place in current REQs and UCs; as one `## Updates` entry in each affected accepted DEC (REQ-003); superseded documents and the QA unchanged. Done on 2026-12-23: 8 REQs and 4 UCs in place, 5 accepted DECs by `## Updates` entry (Updates of 2026-12-23 11:05).
- [x] Task 110.130: Tick the done items in TSK 066a53fa with their outcome. Done on 2026-12-23: A1 to A6 and L1 to L3 (9 of 44).

#### Phase 120: Owner Decisions

- [x] Task 120.100: Term "edge" versus "link" (O3; QA question 7.0030). Decided on 2026-12-23: "edge" (Decisions Made of 2026-12-23 13:15).
- [x] Task 120.110: QA 797b22c3: answer with pointers or mark historical (Q1). Decided on 2026-12-23: mark historical; the open questions 4.0040, 6.0010 and 7.0020 become issues #27, #28 and #29; 7.0030 is answered by Task 120.100.
- [x] Task 120.120: File names with old slugs: rename or accept (S1). Decided on 2026-12-23: keep the old slugs.
- [x] Task 120.130: Stale wording in accepted DECs: `## Updates` entries or accept, per item (W1 to W5). Decided on 2026-12-23: as TSK 066a53fa suggests (W2 to W4 `## Updates` entries; W1 and W5 accepted unchanged).
- [x] Task 120.140: Diagram scope: diagrams for all five UCs or only the existing three; `diagrams/refs/797b22c3-*` regenerate or label historical; `demo-uc*.png` delete or reference (D4, D5). Decided on 2026-12-23: usecase and sequence diagrams for all five UCs with committed renders; `demo-uc*.png` deleted; the refs diagram of QA 797b22c3 labelled historical (follows from Task 120.110).
- [x] Task 120.150: UC open points: RSK 8401d706 in UC 044b6e3d keep or drop (U11); read consistency during a reload decided or re-worded (U13). Decided on 2026-12-23: U11 drop RSK 8401d706; U13 stated as decided.

#### Phase 130: Use Cases

- [x] Task 130.100: UC 98135519 (Create a Node and Wire Up Edges): U1 to U5. Done on 2026-12-23.
- [x] Task 130.110: UC 0b1ae5ce (Edit Graph Data Outside the API): U6 to U9. Done on 2026-12-23.
- [x] Task 130.120: UC 044b6e3d (Find Similar Nodes by Name and Description): U10, U11. Done on 2026-12-23.
- [x] Task 130.130: UC 7f0637c2 (Query the Graph with a Multi-Hop Traversal): U12, U13. Done on 2026-12-23.
- [x] Task 130.140: UC 247fe425 (Manage the GraphMgr Graph): U14, U15. Done on 2026-12-23.

#### Phase 140: Goals, Problem Statement, QA

- [x] Task 140.100: GOL 0503a9d2, GOL 86b457d9, GOL a72b270f (G1 to G3). Done on 2026-12-23.
- [x] Task 140.110: PRB e1dd6083 (P1, P2). Done on 2026-12-23; retitled (term "edge").
- [x] Task 140.120: QA 797b22c3 as decided in Task 120.110 (Q1). Done on 2026-12-23.

#### Phase 150: Diagrams

- [x] Task 150.100: Regenerate the UC diagrams of UC 0b1ae5ce, UC 247fe425 and UC 7f0637c2 (D1 to D3). Done on 2026-12-23.
- [x] Task 150.110: Diagrams and renders as decided in Task 120.140 (D4, D5); update AGENTS.md "diagrams/". Done on 2026-12-23.

#### Phase 160: Remaining Items

- [x] Task 160.100: `spike/perf` references in twelve VCRs and five DECs name the tag `spike-perf-results` (O1; DECs per REQ-003). Done on 2026-12-23.
- [x] Task 160.110: `first-conversation.md` cited with its path (O2). Done on 2026-12-23 in the current REQs, RSKs and GOLs.
- [x] Task 160.120: Slugs as decided in Task 120.120 (S1). Nothing to do: the old slugs stay.
- [x] Task 160.130: DEC `## Updates` entries as decided in Task 120.130 (W1 to W5). Done on 2026-12-23.

#### Phase 161: Fourth Review Follow-Up

- [x] Task 161.100: Id allocation as its own REQ (new REQ and VCR; the clause leaves REQ 2026f706 and VCR ff131e0d AC-007): allocation after the check and reload of the candidate shard, with a new draw if it is read-only (D2); rejection only if no writable shard is left, in the statement (D2); node and edge creates (I5); all-read-only case by 4 096 prepared shards instead of a test switch (E3); references updated. Done on 2026-12-25.
- [x] Task 161.110: REQ e3883e45 statement reduced to one obligation (S1); status evaluated at start after all node shards are loaded, before ready (G2), and on exclusion by background validation under P-c (G1); both reasons reported when both ends fail (I3); update of a dangling edge allowed, it stays dangling (G3, owner decision); VCR 657d0942 follows (G1, G2, G3, I1, I2, I3). Done on 2026-12-25.
- [x] Task 161.120: REQ 6d237d5a: exclusions by background validation also under the single write lock (G1); VCR c1f00430 summary (D1), AC-001 step 2 without chosen ids (E2), AC-006 sequenced external changes and started readers (G5). Done on 2026-12-25.
- [x] Task 161.130: REQ 0acf8b18 statement: the bound includes the wait for the single write lock (G4); VCR 7f0c025c criterion with write load; UC 0b1ae5ce and UC 7f0637c2 follow. Done on 2026-12-25.
- [x] Task 161.140: REQ dbf313a2 and VCR 5bd9544e: an edge that violates its constraints out of band is dangling (E1); REQ 74be7451 "status column" (D3); REQ 8e0cf285 and REQ c7f59a15 "through the API" (D4), REQ c7f59a15 update allowed (G3); REQ 82eed120 pointer (I6). Done on 2026-12-25.
- [x] Task 161.150: UC 247fe425 Extension 2a (D5); UC 0b1ae5ce edge line edited out of band (D6), return step in Extension 4a; UC 98135519 lock name (S2); UC 7f0637c2 Extensions 2a and 4a (I4); VCR 414c04ff prepared data (I1). Done on 2026-12-25.
- [x] Task 161.160: This plan: ACC-009 re-checked (E4), out-of-scope list (D7), Phase 169 suffixes, status and commits (D8). Done on 2026-12-25.
- [x] Task 161.170: Regenerate and re-render the UC diagrams; lint; check by search over all current documents, not only the edited ones. Done on 2026-12-25.

#### Phase 162: Minimal Fix and Follow-Up

- [x] Task 162.100: Fix only what makes documents contradict each other (fifth review): E1 (REQ e3883e45, VCR 657d0942, RSK 6342b261, AGENTS.md: the line is kept, not changed or dropped because the edge is dangling), E2 (VCR c1f00430 AC-001 step order), E3 (VCR 7f0c025c AC-008 assertion on the lock wait removed), D2 (REQ 0bdb2cfa and VCR 975c2f85: creates through the API). Done on 2026-12-25.
- [x] Task 162.110: Move the open design topics (lock fairness and detection bound, outside-edit race, dangling-edge evaluation and reader view, less restatement) and the remaining minor findings of the fifth review into [issue #35](https://github.com/dfch/biz.dfch.GraphMgr/issues/35). Done on 2026-12-25.

#### Phase 165: Review Findings

- [x] Task 165.100: AGENTS.md: "Project state" restated as done (E1); the single-writer enforcement across processes open in issue #31 (G3); the embeddings line points to issue #26 and the owner decisions (I1). Done on 2026-12-23.
- [x] Task 165.110: TSK 066a53fa: Q1 outcome updated to the answers of 2026-12-23 20:28 and issue #31 (E2); Recent Updates entry for the 20:28 changes and issue #31 (G1). Done on 2026-12-23.
- [x] Task 165.120: This plan: ACC-005 addendum (E3); Related PRs / Commits completed and an `### Updates` entry for the 20:28 changes and this phase (G2). Done on 2026-12-23.
- [x] Task 165.130: UC actor names harmonised to User, Developer, Optional SQL query index, Local embedding model and Filesystem (D1). Done on 2026-12-23: the package diagram now shows these five actors (was nine). The actor text is in the form `Name (details)`, because the diagram generator cuts the label at the first "(".
- [x] Task 165.140: UC 98135519: open single-writer enforcement as an assumption with issue #31 (G3); attachments by URI in step 1 (G5); Extension 2a split into fix and retry, Extension 2b returns to a numbered step (D3). Done on 2026-12-23.
- [x] Task 165.150: UC 7f0637c2: Extension 4a with GraphMgr between the user and the SQL index, new extension for a disabled or not yet filled index (D2, G4); Extension 2a cites the owner decision U13 for shard reloads (D5). Done on 2026-12-23: new Extension 4b; the harder-algorithm extension is now 4c; step 4 drawn as a local action of the user.
- [x] Task 165.160: UC 0b1ae5ce: Extension 5a worded to REQ d20e1a61; the cross-shard re-validation of edges after a node change raised as an open issue (D4). Done on 2026-12-23 (open issue in the UC, no GitHub issue; owner to decide).
- [x] Task 165.170: UC 044b6e3d: precondition on available embeddings replaced by an extension (D6); open issue and title aligned with REQ 64d52fab ("nodes and edges"), link lines follow (D7). Done on 2026-12-23: retitled "Find Similar Nodes and Edges by Name and Description"; UC 247fe425 follows.
- [x] Task 165.180: UC 247fe425: extensions split into 4a (ad-hoc SQL index not available) and 5a (embeddings not available) (D9); open issue for issue #31 (G3). Done on 2026-12-23.
- [x] Task 165.190: Regenerate and re-render all UC diagrams; lint all changed documents. Done on 2026-12-23: all UC diagrams regenerated and rendered (PlantUML 1.2026.10, 0 failures); lint passes.

#### Phase 167: Review Follow-Up

- [x] Task 167.100: D4, option 1: REQ d20e1a61 extended (a node change, through the API or by a shard reload, re-validates the edges that reference that node, in any shard, and updates their invalid-line and read-only status); VCR 414c04ff gets a criterion for it; UC 0b1ae5ce Extension 5a follows, its open issue is closed. Done on 2026-12-24: REQ statement, Description and `## Notes`; VCR AC-008 and `## Updates`; UC 0b1ae5ce Extension 5a (new step 3), Extension 4a and Failed End Condition.
- [x] Task 167.110: D8: the 11:03 `## Updates` entry of DEC 2c4a32c5 restored to the GOL title only; the PRB title as its own 13:20 entry. Done on 2026-12-24; the new entry notes that it was split out.
- [x] Task 167.120: S1, option A: the opening of the Scope of each UC shortened, so that the generated system participant label is short. Done on 2026-12-24: labels "GraphMgr write path", "GraphMgr change detection", "GraphMgr similarity search", "GraphMgr query path", "GraphMgr as a whole".
- [x] Task 167.130: S1, option B: long messages and notes in the sequence diagrams wrapped (`skinparam maxMessageSize`, wrapped notes), if the specmgr PlantUML check accepts it; AGENTS.md "diagrams/" follows. Done on 2026-12-24: `skinparam maxMessageSize 300`, notes wrapped at 100 characters; `specmgr plantuml-check` passes; PNG widths 1 556 to 1 841 px (were 3 145 to 5 998); AGENTS.md documents the wrapping, the label rule and the pinned image digest.
- [x] Task 167.140: I2: REQ 64d52fab `## Notes` pointer to issue #26 and the owner decisions; I3: PRB `## More Information` sentence on the 2026-10 wording ("ABI" = today's core library); I4: UC 7f0637c2 Performance Target points to REQ 82eed120 and VCR a6559738; I5: QA 797b22c3 status list accounts for the answered part of 5.0060. Done on 2026-12-24.
- [x] Task 167.150: Regenerate and re-render the UC diagrams; lint all changed documents. Done on 2026-12-24: rendered with `plantuml/plantuml:1.2026.10@sha256:2cf2f097…` with `--network none` (the image pinned by the CI gate of PR #32); every committed `.svg` under `diagrams/` is byte-identical to a fresh render; `specmgr diagram uc all --check` passes; lint passes.

#### Phase 168: Second Review Follow-Up

- [x] Task 168.100: E1: date in the split `## Updates` entry of DEC 2c4a32c5 corrected. Done on 2026-12-24.
- [x] Task 168.110: S1, E2, E3, G1, G2: the cross-shard re-validation moved from REQ d20e1a61 into the new REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6 (Cross-Shard Edge Re-Validation on Node Change), reload path only, with the index of excluded edge lines, the SQL index rows and the writer lock; REQ d20e1a61 keeps only the release by re-validation; REQ 0acf8b18 Description follows (G1). Done on 2026-12-24.
- [x] Task 168.120: G3, D1: new VCR 657d0942-365a-4472-bc77-a110b5949ac0 for REQ e3883e45 (removal, restore, both shards, endpoint constraint, invalid node line, SQL rows, atomicity, inspection); AC-008 removed from VCR 414c04ff, its AC-005 reworded. Done on 2026-12-24.
- [x] Task 168.130: D2: UC 98135519 node and edge variants of the invalid-shard and changed-shard extensions (2a, 2b, 4c, 4d), each returning to its own step. Done on 2026-12-24.
- [x] Task 168.140: D3, D9, E2: UC 0b1ae5ce Extension 5a renumbered to 4b and aligned with REQ e3883e45 (reload path, SQL rows, writer lock, node changed or invalidated, restore outside the API, edge lines deleted outside the API). Done on 2026-12-24.
- [x] Task 168.150: D4: UC 247fe425 Failed End Condition and Extension 2a cover the cross-shard re-validation. Done on 2026-12-24.
- [x] Task 168.160: D8, G2: UC 7f0637c2 Extension 4b names its condition "at Extension 4a step 2" (nested numbers such as 4a2a are rejected by the specmgr UC format); Extension 2a includes the re-validation in the reload. Done on 2026-12-24.
- [x] Task 168.170: D5: RSK 6342b261 cause, consequence, mitigation and an update note for the cross-shard re-validation; assessment values unchanged, proposed for owner review. Done on 2026-12-24.
- [x] Task 168.180: D6, D7: this plan's scope, a new REQ-011 and ACC-009, Current Status and Related PRs / Commits. Done on 2026-12-24.
- [x] Task 168.190: I1: AGENTS.md architecture bullet; I2: covered by the Related Artifacts of the new REQ e3883e45 (REQ d20e1a61 links it); I3: `## Updates` entry in DEC 1aa08a7f. Done on 2026-12-24.
- [x] Task 168.200: Regenerate and re-render the UC diagrams with the pinned image; lint all changed documents. Done on 2026-12-24: every `.svg` under `diagrams/` byte-identical to a fresh render, `specmgr diagram uc all --check` passes.

#### Phase 169: Dangling Edges (Option B)

- [x] Task 169.100: REQ e3883e45 rewritten as "Dangling Edges": an otherwise valid edge whose `src` or `dst` does not resolve to a valid node, or whose endpoint type is not allowed, stays loaded and in its shard, is marked dangling and reported, is not followed by traversals, does not make its shard read-only, and is active again as soon as the condition no longer holds; VCR 657d0942 rewritten to match (including the edge invalid for its own reason, G4, and readers that see a partial edge set, S1). Done on 2026-12-24.
- [x] Task 169.110: REQ d20e1a61 limited to local failures (parse, schema, wrong shard, duplicate id); VCR 414c04ff follows (the two edge conditions move to VCR 657d0942; AC-004 per Task 169.130). Done on 2026-12-24.
- [x] Task 169.120: G1: REQ 2026f706: GraphMgr allocates the id of every new entity and ignores a caller-supplied id; VCR ff131e0d criterion. Done on 2026-12-24.
- [x] Task 169.130: I1: the id is chosen so that the entity's shard is writable; UC 98135519 Extensions 2a and 4c reduced to the case that no writable shard is left; VCR 414c04ff AC-004 testable again (E2). Done on 2026-12-24.
- [x] Task 169.140: G2: REQ 6d237d5a: every shard reload (change detection, full sweep, reload before an API write) runs under the same single write lock as the API writes; VCR c1f00430 criterion; DEC ad34e8d1 `## Updates` entry. Done on 2026-12-24.
- [x] Task 169.150: REQ 74be7451, REQ 8e0cf285, REQ c7f59a15, REQ 0acf8b18: Descriptions for dangling edges (SQL `dangling` column, cascade includes dangling edges, out-of-band dangling edges); GOL 0503a9d2 (E1); RSK 6342b261 (cause, trigger, consequence, mitigation; D2). Done on 2026-12-24.
- [x] Task 169.160: UCs 0b1ae5ce, 247fe425, 7f0637c2 and 98135519 for dangling edges, I1 and the reader-visibility reason (D1); I3, I4. Done on 2026-12-24.
- [x] Task 169.170: DEC 1aa08a7f `## Updates` entry (the mechanism of the entry of 2026-12-24 23:30 replaced by dangling edges); AGENTS.md; one name for the lock, "single write lock" (D5); no quoted reason strings in the VCRs (I2); D4. Done on 2026-12-24.
- [x] Task 169.180: This plan: REQ-011 and ACC-009 rewritten for dangling edges; open owner review of the RSK 6342b261 values listed (D3). Done on 2026-12-24.
- [x] Task 169.190: Regenerate and re-render the UC diagrams with the pinned image; lint all changed documents; self-check against the third review findings. Done on 2026-12-24.

#### Phase 170: Close-Out

- [x] Task 170.100: Lint and validate all changed documents; check ACC-004 and ACC-007 by search. Done on 2026-12-23: `specmgr lint` passes on all 54 changed documents; no superseded document and nothing in `docs/history/` changed; the bodies of the accepted DECs outside `## Updates` are byte-identical to `dev`; the searches of ACC-004 and ACC-007 find only the expected places.
- [x] Task 170.110: TSK 066a53fa `done`; pull request into `dev`. TSK `done` on 2026-12-23; [PR #30](https://github.com/dfch/biz.dfch.GraphMgr/pull/30) opened on 2026-12-23.
- [x] Task 170.120: After the merge: close issue #22; this plan `done`. Done on 2026-12-25: PR #30 merged as 364ea7467 at 2026-12-25 01:25:20 +01:00; issue #22 closed by the merge; this plan `done`.

## Progress

### Current Status

**As of 2026-12-25**: All 44 TSK items done, TSK 066a53fa `done`, all acceptance criteria met; review findings fixed in Phase 165; review follow-up (D4, D8, S1, I2 to I5) done in Phase 167; second review follow-up done in Phase 168; dangling edges (option B), id allocation and reloads under the lock done in Phase 169. RSK 6342b261 assessment values confirmed by the owner on 2026-12-25 (residual unchanged); fourth review follow-up done in Phase 161; minimal fix of the fifth review done in Phase 162, open design topics and minor findings moved to issue #35. Done: [PR #30](https://github.com/dfch/biz.dfch.GraphMgr/pull/30) merged into `dev` on 2026-12-25 (364ea7467), issue #22 closed, this plan `done`. Follow-up issues: #26 (search design), #27 (query operations), #28 (authentication and network interfaces), #29 (type evolution), #31 (single-writer enforcement); QA questions 0.0060 and 0.0070 answered by the owner (Decisions Made of 2026-12-23 20:28).

### Blockers

- None.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-25 01:25:56.231+01:00 - Closed after merge of PR #30

[PR #30](https://github.com/dfch/biz.dfch.GraphMgr/pull/30) was merged into `dev` as 364ea7467 (2026-12-25 01:25:20 +01:00), after `dev` (CI foundation of PR #32) had been merged into the branch (76d51af15) and all CI checks passed. Issue #22 was closed by the merge. Task 170.120 done; this plan is `done`. Open follow-ups: issues #26 (search design), #27 (query operations), #28 (authentication and network interfaces), #29 (type evolution), #31 (single-writer enforcement across processes), #35 (concurrency and consistency semantics, with the remaining review findings). The `diagrams` gate can now become a CI job (FEAT feat-25-ci-foundation).

#### 2026-12-25 00:50:30.000+01:00 - Phase 162: minimal fix; follow-up issue #35

The fifth `/review-feature` run (b129b082e..af1fc1262) found nothing blocking; four items should be fixed (E1, E2, E3, D1) and two were design issues (G1 lock fairness, D1 outside-edit race). Fixed here: E1, E2, E3 and D2. Moved to [issue #35](https://github.com/dfch/biz.dfch.GraphMgr/issues/35): G1, D1 and the minor findings G2 to G4, D3 to D8, S1, S2, I1 to I4, together with the design topics "dangling-edge evaluation and reader view" and "less restatement". I5 (af1fc1262 in the commit list) is done.

#### 2026-12-25 00:30:00.000+01:00 - Phase 161: fourth review follow-up done

The fourth `/review-feature` run (3bf15a17b..b129b082e) found E1 to E4, G1 to G5, D1 to D8, S1, S2 and I1 to I6. Fixed in Phase 161: id allocation moved into the new REQ 0bdb2cfa with VCR 975c2f85; REQ e3883e45 reduced to one obligation, with the status evaluated at start and on exclusion by background validation, every reason reported, and updates of dangling edges allowed (owner decision); REQ 6d237d5a covers exclusions; REQ 0acf8b18 includes the lock wait (VCR 7f0c025c AC-008, RSK 861a5931); REQ dbf313a2 and VCR 5bd9544e treat out-of-band violations as dangling; REQ 74be7451, 8e0cf285, c7f59a15, 82eed120 Descriptions; VCRs 657d0942, 414c04ff, c1f00430, ff131e0d; UCs 98135519, 0b1ae5ce, 247fe425, 7f0637c2 with their diagrams; AGENTS.md. The check of this phase searched all current documents for each replaced phrase (not only the edited ones) and found two more places (RSK 861a5931, VCR 7f0c025c `## More Information`), both fixed.

#### 2026-12-24 23:56:00.000+01:00 - Phase 169: dangling edges, id allocation, reloads under the lock

The third `/review-feature` run (47be71eac..3bf15a17b) found E1, E2, G1 to G4, D1 to D5, S1, I1 to I4. The owner chose option B (dangling edges) instead of finishing the cross-shard locking, and accepted G1, G2 and I1. Phase 169 applied it: REQ e3883e45 rewritten as "Dangling Edges" with VCR 657d0942; REQ d20e1a61 and VCR 414c04ff for local failures only; REQ 2026f706 and VCR ff131e0d for id allocation; REQ 6d237d5a and VCR c1f00430 for reloads under the lock; Descriptions of REQ 0acf8b18, 74be7451, 8e0cf285 and c7f59a15; GOL 0503a9d2; RSK 6342b261; UCs 98135519, 0b1ae5ce, 247fe425 and 7f0637c2 with their diagrams; `## Updates` entries in DEC 1aa08a7f and DEC ad34e8d1; AGENTS.md. G3 (cascade and excluded edges) is resolved by option B: dangling edges are in the in-memory graph. Self-check by search: no current document outside history entries describes the replaced mechanism; lint passes; all SVGs byte-identical to the pinned render. Self-check instead of a fourth review, as proposed to the owner.

#### 2026-12-24 23:31:00.000+01:00 - Phase 168: second review follow-up done

The `/review-feature` delta run of 2026-12-24 over 8c2c7c3d1..47be71eac confirmed the Phase 165 and 167 fixes except D3 (incomplete) and the D8 date, and found knock-on gaps of the D4 change. Phase 168 fixed them all: new REQ e3883e45 and VCR 657d0942; REQ d20e1a61, REQ 0acf8b18, VCR 414c04ff, RSK 6342b261 updated; UCs 98135519, 0b1ae5ce, 247fe425, 7f0637c2 revised and their diagrams re-rendered with the pinned image; DEC 2c4a32c5 date and DEC 1aa08a7f `## Updates` entry; AGENTS.md; this plan's scope, REQ-011 and ACC-009.

#### 2026-12-24 23:06:00.000+01:00 - Phase 167: review follow-up done

- D4 decided by the owner and applied: REQ d20e1a61 (statement extended), VCR 414c04ff (AC-008), UC 0b1ae5ce. This widens the scope of this feature to one REQ and its VCR (Decisions Made of 2026-12-24 23:02).
- D8 fixed in DEC 2c4a32c5 (`## Updates` only; the body is still as of acceptance).
- S1: Scope openings of the five UCs shortened; sequence diagrams wrapped; widths now 1 556 to 1 841 px.
- I2 to I5 applied; I6 not done.
- Coordination with FEAT feat-25-ci-foundation (PR #32, CI gate `diagrams`): renders use the image pinned there (`plantuml/plantuml:1.2026.10@sha256:2cf2f097…`), through stdin/stdout because file-based rendering names the output after the `@startuml` title.

#### 2026-12-23 20:52:00.000+01:00 - Phase 165: review findings fixed

The `/review-feature` run of 2026-12-23 over a6d1d73b0..8c2c7c3d1 found 3 errors, 5 gaps, 9 discrepancies, 2 code smells and 6 improvements; it confirmed lint, the unchanged superseded and history documents, the `## Updates`-only changes of the accepted DECs, current link titles, valid references and complete renders. Fixed as recommended (owner instruction): E1 to E3, G1 to G5, D1 to D7, D9 and I1 (Tasks 165.100 to 165.190). D4 is worded to REQ d20e1a61, and the cross-shard re-validation of edges is an open issue in UC 0b1ae5ce for the owner. Not done (owner's choice, not requested): D8 (the 11:03 `## Updates` entry of DEC 2c4a32c5 was extended at 13:20 instead of getting a new entry), S1 and S2 (long participant labels from the Scope paragraphs), I2 to I6.

#### 2026-12-23 20:28:32.305+01:00 - Owner answers to the remaining QA questions; issue #31

QA 797b22c3 records the answers to 0.0060 and 0.0070; [issue #31](https://github.com/dfch/biz.dfch.GraphMgr/issues/31) carries 5.0060 (single-writer enforcement); TSK 066a53fa item O1 records that the dataset generator goes into the library repository (Decisions Made of 2026-12-23 20:28).

#### 2026-12-23 13:30:00.000+01:00 - Phases 130 to 170.100 done

- UCs (Phase 130): the five UCs rewritten to the accepted DECs and current REQs; each carries a rewrite note under `### Notes`.
- GOLs, PRB, QA (Phase 140): GOL 0503a9d2, GOL 86b457d9, GOL a72b270f rewritten in place with `## Notes` and Related Artifacts; PRB e1dd6083 Future State and references, retitled "Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control" (change note under `## More Information`, the PRB format has no `## Notes`); QA 797b22c3 marked historical with a status list of all pending questions. Found while doing so: besides the four questions named in TSK 066a53fa, 0.0060 (who uses GraphMgr), 0.0070 (first-release scope) and the enforcement part of 5.0060 (one process per data directory) are still open; they are listed in the QA, without an issue.
- Diagrams (Phase 150): `specmgr diagram uc all` for the usecase and package diagrams; sequence diagrams from `get_uc_sequence_skeleton`, every marker attributed; rendered through `plantuml/plantuml:1.2026.10` via stdin/stdout (the title-based output name would make the usecase and sequence renders of a UC collide), PNG with `PLANTUML_LIMIT_SIZE=16384` (the default clips at 4 096 px). Refs diagram labelled historical; demo PNGs deleted; AGENTS.md "diagrams/" rewritten.
- Remaining items (Phase 160): O1 in twelve VCRs and, by `## Updates` entry, in the five spike DECs; O2 in 14 REQs, 4 RSKs and GOL 1585066f; W2 to W4 `## Updates` entries.
- Close-out (Task 170.100): lint passes on all 54 changed documents; accepted DEC bodies outside `## Updates` unchanged; TSK 066a53fa `done`.

#### 2026-12-23 11:05:00.000+01:00 - Phase 110 done: README.md, link titles, TSK items ticked

- README.md (A6, Task 110.110): plain-text sharded JSONL, GraphMgr runs no git, core library (.NET API) as the single write path, REST and MCP planned as thin wrappers, status line; `docs/txt/` and `.specmgr/feat/` added; the Python package named a placeholder.
- Link titles (L1 to L3, Task 110.120), in place: REQ 18ddd689, REQ c555b7c1, REQ cbad3818 and UC 247fe425 (GOL 1585066f); UC 0b1ae5ce (REQ fd11706d, REQ d20e1a61) and UC 98135519 (REQ cbad3818); REQ fd11706d and REQ 31526585 (RSK 861a5931); REQ 06f32855, REQ 2d49ee21, REQ 74be7451 and UC 044b6e3d (RSK 8401d706; UC 044b6e3d also links RSK 37596920, because it means re-embedding). No `## Notes` entry in the REQs: a link-title refresh does not change a statement.
- Link titles in accepted DECs, by `## Updates` entry (REQ-003; Decisions Made of 2026-12-23 11:00): DEC 0256d6fe, DEC 2c4a32c5, DEC 9bfe464d (GOL 1585066f), DEC 1aa08a7f (REQ d20e1a61, REQ fd11706d, RSK 861a5931), DEC d44f7a55 (REQ 6d237d5a, RSK 8401d706 and RSK 37596920).
- Unchanged, as L1 allows: the superseded DEC a6235507 and DEC 3cccd4cb, the superseded REQ 41498f3b, REQ d851888c and REQ e40ca5ca, and QA 797b22c3.
- TSK 066a53fa: A1 to A6 and L1 to L3 ticked with their outcome (Task 110.130). A1 is ticked with the final toolchain lines left to the implementation feature (REQ-008).

#### 2026-12-23 11:00:51.875+01:00 - Created

Created from TSK 066a53fa-5f53-4b60-9476-a990cf646b0d (44 items) for [issue #22](https://github.com/dfch/biz.dfch.GraphMgr/issues/22). Branch `feat-22-spec-followup` from `dev` at a6d1d73b0; AGENTS.md (A1 to A5) already done in commit 019680c2a.

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-25 00:50:00.000+01:00 - Stop the review loop; minimal fix and follow-up issue #35 (owner decision)

The five reviews did not converge: each round reviewed the text of the previous round and found about as many new gaps as it closed, because the later phases of this feature specified new concurrency and consistency rules inside a documentation-alignment feature, and each rule is restated in many documents. The owner decided to close this feature with a minimal fix of the contradictions (Phase 162) and to move the open design topics and the remaining minor findings into [issue #35](https://github.com/dfch/biz.dfch.GraphMgr/issues/35), to be planned and refined before spec text is written. No further review of this feature.

#### 2026-12-25 00:22:32.377+01:00 - Fourth review: Phase 161; dangling edges can be updated (owner decisions)

- The fourth review round is Phase 161 (owner's choice of number; the numbering has no free phase between 169 and 170).
- G3: an API update of a dangling edge is allowed; `src`, `dst` and type are immutable, so the update cannot change why the edge is dangling, and the edge stays dangling. Creating a dangling edge stays rejected (REQ c7f59a15, REQ dbf313a2).
- All other findings of the fourth review fixed as recommended (owner "go ahead"): G1 (background exclusion under P-c handled like a reload), G2 (status at start after all node shards), G4 (the detection bound includes the lock wait), G5, E1 to E4, D1 to D8, S1 (REQ e3883e45 reduced to one obligation; id allocation moved into its own REQ), S2, I1 to I6.

#### 2026-12-25 00:05:00.000+01:00 - RSK 6342b261 residual unchanged (owner decision)

The owner keeps the residual assessment of RSK 6342b261 at Probability 2, Impact 2 (initial Probability 3, Impact 3 unchanged); recorded in the RSK. This closes the owner review of Phases 168 and 169.

#### 2026-12-24 23:47:45.940+01:00 - Dangling edges instead of cross-shard locking; ids, reloads under the lock (owner decisions; Phase 169)

- Option B: failures are split by what they depend on. Local failures of a line (it does not parse, violates its type, lies in the wrong shard, duplicates an id; merge-conflict markers) stay invalid lines: excluded, reported, shard read-only (REQ d20e1a61). An otherwise valid edge whose `src` or `dst` does not resolve to a valid node, or whose endpoint node type is not allowed, is a dangling edge: it stays loaded and in its shard, is marked and reported, is not followed by traversals, and does not make its shard read-only; it is active again as soon as the condition no longer holds (REQ e3883e45, rewritten). This reverses the part of the owner decision of 2026-12-22 (RSK 6342b261) that made such an edge an invalid line, and replaces the cross-shard re-validation with locking of Phase 167 and 168. Reason: the three reviews of 2026-12-23 and 2026-12-24 showed that locking shards for failures that depend on other files needs an index of excluded edges, cross-shard locking and release, and special cases in the cascade delete.
- G1: GraphMgr allocates the id of every new entity and ignores a caller-supplied id (REQ 2026f706).
- I1: the allocated id is chosen so that the entity's shard is writable.
- G2: every shard reload runs under the same single write lock as the API writes (REQ 6d237d5a); reads still take no lock.

#### 2026-12-24 23:30:30.000+01:00 - Second review: node ids, separate REQ (owner decisions; Phase 168)

- E2: an API caller cannot choose a node's id; GraphMgr allocates it (UC 98135519, REQ 2026f706). A node deleted outside the API is restored only by putting its line back in the shard file. The API-create path is dropped from the re-validation.
- S1: the cross-shard re-validation is its own REQ (REQ e3883e45), limited to the reload path; REQ d20e1a61 keeps only the release by re-validation.
- All other findings of the second review (E1, E3, G1 to G3, D1 to D9, I1 to I3) fixed as recommended. RSK 6342b261 assessment values kept unchanged, proposed for owner review.

#### 2026-12-24 23:02:21.106+01:00 - Review follow-up: D4, D8, S1, I2 to I5 (owner decisions; Phase 167)

- D4: option 1, decided now and in this feature (scope widened to REQ d20e1a61 and VCR 414c04ff): when a node is created, changed or removed, through the API or by the reload of its shard, GraphMgr re-validates the edges whose `src` or `dst` is that node, in whatever shard they are, and updates their invalid-line status and the read-only status of their shards. Deleting a node out of band makes its edges invalid at once; restoring it makes them valid again and releases their shards without a change of the edge shard files.
- D8: fix (separate `## Updates` entry for the PRB title in DEC 2c4a32c5).
- S1: options A and B (short Scope openings, wrapped messages and notes); S2 is already resolved by Task 165.130.
- I2, I3, I4 (as a pointer, no copied figures), I5: do. I6: not done (a link-title and path refresh needs no `## Notes` entry, Design Notes).

#### 2026-12-23 20:28:32.305+01:00 - Remaining QA questions, dataset generator, PRB title (owner decisions)

- QA 0.0060 (who uses GraphMgr): GraphMgr is a library; an HTTP wrapper and an MCP server are built on it, and other tools and programs use these components. Besides agents (through MCP), users work with GraphMgr through such tools in different environments, for example SysML modelling, mind maps, and a reference TUI application that visualizes the graph. Recorded in QA 797b22c3; input for issues #27 and #28.
- QA 0.0070 (first-release scope), preliminary: the basic CRUD functions of the library for nodes and edges, and the extensibility ("plugins") for loading additional types; the rest is not decided yet. Recorded in QA 797b22c3.
- QA 5.0060 (single-writer enforcement): not decided; direction: a mutex on the same system, a lock file across systems that is friendly to file-sync tools such as Seafile (no frequent rewrites). Carried forward as [issue #31](https://github.com/dfch/biz.dfch.GraphMgr/issues/31).
- O1 (dataset generator): it goes into the same repository as the GraphMgr library. Recorded on item O1 of TSK 066a53fa.
- P1 (PRB title): the new title "Generic Typed Node/Edge Graph with Plain-Text Storage under Version Control" is confirmed.

#### 2026-12-23 13:15:38.567+01:00 - Phase 120: owner decisions on O3, Q1, S1, W1 to W5, D4, D5, U11, U13 (REQ-010)

All as recommended:

- O3 (Task 120.100): the single term is "edge"; current documents use it; superseded documents, `docs/history/` and the QA keep "link".
- Q1 (Task 120.110): QA 797b22c3 is marked historical, superseded by the DECs and REQs; its pending questions are not answered one by one. The open questions are carried forward as GitHub issues: 4.0040 (query operations) as [issue #27](https://github.com/dfch/biz.dfch.GraphMgr/issues/27), 6.0010 (authentication, authorization, network interfaces) as [issue #28](https://github.com/dfch/biz.dfch.GraphMgr/issues/28), 7.0020 (type evolution, `schema_version`) as [issue #29](https://github.com/dfch/biz.dfch.GraphMgr/issues/29); 7.0030 is answered by O3.
- S1 (Task 120.120): the old slugs stay; ids are stable and the H1 is authoritative (AGENTS.md).
- W1 to W5 (Task 120.130): as TSK 066a53fa suggests: `## Updates` entries for the RSK outcomes in DEC d44f7a55 (W2), DEC 1aa08a7f (W3) and DEC 0256d6fe (W4); W1 and W5 accepted unchanged.
- D4, D5 (Task 120.140): usecase and sequence diagrams for all five UCs, with committed `.svg` and `.png` renders; `diagrams/refs/demo-uc.png` and `demo-uc-seq.png` deleted; `diagrams/refs/797b22c3-*` labelled historical.
- U11 (Task 120.150): UC 044b6e3d drops the link to RSK 8401d706 and keeps RSK 37596920.
- U13 (Task 120.150): UC 7f0637c2 states read consistency as decided: a traversal sees the graph as it was before or after each complete write or shard reload (DEC ad34e8d1, REQ 0acf8b18); the mechanism is an implementation detail.

#### 2026-12-23 12:50:00.000+01:00 - Search design: lexical search and static embeddings (owner decisions; input for the search DEC, [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26))

Owner decisions of 2026-12-23 on the open embedding design of REQ 64d52fab, DEC 1b5181b9 and DEC d44f7a55. Out of scope for this feature (no new design decisions); the search DEC and the REQ, VCR and RSK changes are tracked in [issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26).

- Lexical search: yes. Word search over `name` and `description` with base forms, German compound splitting, and case and accent folding is the standard search.
- Static embeddings (Model2Vec class): OK, for similarity search, in-process in C#, CPU only.
- Python helper process ("sidecar"): rejected.
- Deferred: GPU support (with CPU fallback), transformer embeddings (bge-small class), entity recognition.
- No spike at this time. If a measurement is run later, it runs on `nxt` only.

Effect on this feature: UC 044b6e3d and GOL a72b270f (Tasks 130.120 and 140.100) name neither a sidecar nor a vector store; they describe search over `name` and `description` and point to issue #26 for the search design.

#### 2026-12-23 11:00:51.875+01:00 - Old titles in accepted DECs as `## Updates` entries

L2 leaves the choice open for DEC bodies (an `## Updates` note, or accept as "as of acceptance"). Applied to L1 to L3 alike: each affected accepted DEC gets one `## Updates` entry with the current titles, and its link lines stay as of acceptance, as in FEAT feat-4-spike-cmp ("The titles and the wording above are as of acceptance and are not changed"). Agent default under the owner's instruction "do the small items"; confirmed by the owner on 2026-12-23 for the five DECs 0256d6fe, 2c4a32c5, 9bfe464d, 1aa08a7f and d44f7a55.

### Related PRs / Commits

- 019680c2a docs(agents): align AGENTS.md with the accepted spike DECs (issue #22, A1-A5, D4)
- 81775770f docs: FEAT plan feat-22-spec-followup; README.md, current link titles (issue #22, Phase 110)
- c6df356ba docs(feat): owner decisions: DEC updates OK, search design (issue #26)
- 90c8b3fdb docs(feat): Phase 120 owner decisions; issues #27-#29 for open QA questions
- 383fe9ef8 docs: rewrite UCs, GOLs, PRB; mark QA historical (Phases 130-140)
- 5c1457a31 docs(diagrams): diagrams for all five UCs with renders (D1-D5)
- 0b0720465 docs: O1, O2, W2-W5; TSK 066a53fa done; feat-22 close-out (Phases 160-170)
- ba5dfaf2e docs(feat): PR #30 opened (Task 170.110)
- 8c2c7c3d1 docs: owner answers to QA 0.0060 and 0.0070, issue #31 for 5.0060, dataset generator in the library repo
- 1a7f86e33 docs: fix review findings (Phase 165)
- 47be71eac docs: review follow-up D4, D8, S1, I2-I5 (Phase 167)
- 3bf15a17b docs: second review follow-up, cross-shard re-validation as its own REQ (Phase 168)
- bcea560fd docs: dangling edges (option B), id allocation, reloads under the lock (Phase 169)
- b129b082e docs: RSK 6342b261 residual unchanged (owner decision)
- af1fc1262 docs: fourth review follow-up (Phase 161)
- [PR #30](https://github.com/dfch/biz.dfch.GraphMgr/pull/30): feat-22-spec-followup into `dev`

### More Information

The full checklist with the deciding DEC or REQ and a suggested change per item is TSK 066a53fa-5f53-4b60-9476-a990cf646b0d, `docs/tsk/en/06/`.
