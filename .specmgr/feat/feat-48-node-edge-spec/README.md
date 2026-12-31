---
classification: null
created: '2026-12-31T09:47:22.204+01:00'
id: feat-48-node-edge-spec
status: done
type: feat
updated: '2026-12-31T20:07:22.374+01:00'
version: 1.0.0
---

# Feature: Node and Edge: Align the Specification with QA 0f5ed941

## Plan

### Overview

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 ("GraphMgr Node and Edge Design", merged in [PR #47](https://github.com/dfch/biz.dfch.GraphMgr/pull/47)) decided the design of nodes and edges; its section "Decisions in force (as of 2026-12-31)" lists every decision, and its question 0.0010 lists the affected documents. QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 answered type identity and versions (7.0010 to 7.0030, 7.0060).

Goal: unambiguous, complete and consistent REQs and DECs that capture these decisions, and no current document that contradicts them. Tracking issue: [#48](https://github.com/dfch/biz.dfch.GraphMgr/issues/48).

### Requirements

- REQ-001: Every decision of "Decisions in force" (QA 0f5ed941) and of QA 6395a109 7.0010 to 7.0030 and 7.0060 is captured in a REQ or DEC. What the QA marks as open stays open; no decision is added.
- REQ-002: The REQs and DECs are unambiguous, complete and consistent with each other, and no current specification document contradicts them.
- REQ-003: The repository conventions hold: documents are changed with the specmgr MCP tools; an accepted DEC changes only through `## Updates`; a REQ change is recorded in its `## Notes`; a changed UC gets regenerated diagrams.

### Acceptance Criteria

- [x] ACC-001: The final review (Phase 150) confirms REQ-001 and REQ-002: each decision is traced to the document that captures it, no contradiction and no added decision is found, and every finding is resolved.
- [x] ACC-002: The two new DECs are accepted by the owner. Met on 2026-12-31.
- [x] ACC-003: `just validate` and `just diagrams` pass (REQ-003). Met on 2026-12-31.

### Scope

#### Included

- New DECs and REQs, amendments of existing REQs and their VCRs, `## Updates` entries in accepted DECs, and the alignment of UCs, VCRs, GOLs and RSKs that still use replaced terms.
- Comments on issues #27, #29 and #35 that point to the result.

#### Explicitly Out Of Scope

- New design decisions; a gap found while writing goes back to the owner.
- Implementation, including the C# draft in `src/Biz.Dfch.GraphMgr.Model` (it already follows the decisions).
- The open questions of QA 6395a109 (7.0040, 7.0050, 7.0070 to 7.0090; issue #29) and search (issue #26).
- Superseded documents and `docs/history/`.

### Dependencies

#### Depends On

- PR #47 (merged 2026-12-31).

#### Blocks

- None.

### Design Notes

Source: "Decisions in force" in QA 0f5ed941, with its questions for details; text marked "[Replaced ...]" is no source. Question numbers are always cited with their QA ("QA 0f5ed941 7.0020"), because both QAs use 7.0010 to 7.0030 for different questions.

Order: the DECs first and the new REQs next, because the amended REQs refer to them; then the amendments; then the alignment of the rest; last the review.

Placement: decisions about what is stored and how (line format, type identity) go into DECs; required behaviour goes into REQs. The flag name for undirected JSON edge types and the position of the version segment stay open, as in the QA.

### Related Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern

### Task List

#### Phase 100: Plan Review

- [x] Task 100.100: The owner approves this plan. Approved 2026-12-31.

#### Phase 110: DECs

- [x] Task 110.100: New DEC "line format": flat; camelCase keys; pinned core order, type-specific attributes after it in declaration order; default values omitted, `null` rejected; reserved names (case-insensitive, frozen at the first release); timestamps in UTC with three millisecond digits and `Z`; ETag (XXH3 of the stored line without its line ending, never stored); no `schema_version`; non-canonical hand-edited lines accepted, other lines of a rewritten shard written back byte for byte (QA 0f5ed941 1.0010, 5.0010, 7.0010, 7.0020).
- [x] Task 110.110: New DEC "type identity and versions": the type string is the full .NET name; user types in their own namespace; a rename is a new type; versioned namespace `V<major>_<minor>_<patch>` (segment position open); unversioned types; a JSON type declares namespace and version in its envelope (QA 6395a109 7.0010 to 7.0030, 7.0060; QA 0f5ed941 7.0030).
- [x] Task 110.120: `## Updates` entry in DEC 39d5bf8d: the envelope now carries namespace and version, and type names are full .NET names; see the new DEC of Task 110.110.
- [x] Task 110.130: The owner accepts both new DECs. Accepted 2026-12-31.

#### Phase 120: New REQs

- [x] Task 120.100: New REQ "category, status and labels", with its VCR (REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2, VCR 7cc7e93d-d59e-4454-ad80-bf3b656acbda) (QA 0f5ed941 1.0020, 1.0030, 1.0040, 1.0050, 1.0090).
- [x] Task 120.110: New REQ "list changes and conditional writes" (REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329, VCR d88bf73d-6208-4462-aeb6-344738bda0fd): replace, add and remove for every list attribute, ETag on writes, writes that change no value (QA 0f5ed941 1.0060, 1.0010, 5.0010), with its VCR.
- [x] Task 120.120: New REQ "entity filters" (REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185, VCR 4035325c-3049-4ddf-a06c-fa4341a4872a): labels any-of and all-of, category and status "is" and "one of", edge count by type, direction and edge filter (isolated node), `created`/`updated` absolute and relative, AND-combined, also in traversals; the in-memory inverted index and the values-in-use operation (QA 0f5ed941 4.0010, 2.0010), with its VCR.

#### Phase 130: Amend Existing REQs and Their VCRs

- [x] Task 130.100: REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity): core set without `schema_version`, `created_by`, `updated_by`; `name` and `description` rules; text rules (UTF-8, code points, 4 096); `Node` and `Edge` not abstract, custom types derive from them; references to the new REQs and DECs.
- [x] Task 130.110: REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (Node) and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6, retitled "Files by URI", with VCR d4639566-8f57-4722-bfbc-7a59d010a9e2 retitled accordingly: `files`.
- [x] Task 130.120: REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (Edge): no `directed`; undirected edge types (`IUndirectedEdge`, an envelope flag with its name open); the rules of QA 0f5ed941 1.0070 and 1.0100; VCR 05aaee87-40b0-4d7e-b572-67337dbd2aaf.
- [x] Task 130.130: REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (deterministic storage) by reference to the line-format DEC; VCR 8b527b1a-6819-4074-b766-0facd8421c66.
- [x] Task 130.140: The remaining REQs and their VCRs: REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (no `schema_version`), REQ d20e1a61-7dad-4978-812b-53f35287acf4 (non-canonical lines, unknown properties, `"category":""`), REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (undirected edges in traversals, filters), REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (labels table), REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (`Biz.Dfch.GraphMgr.Model` in the allow-list); REQ dbf313a2-9d40-4d7b-9938-2ebb4b43d816 and REQ c555b7c1-c3ab-4f28-a38c-ec1bb1003e53 checked and changed only if needed.

#### Phase 140: Align the Rest

- [x] Task 140.100: Derived states named `dangling`, `readOnly`, `missingType`, never "status": REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, VCR 657d0942-365a-4472-bc77-a110b5949ac0, RSK 6342b261-1cd0-4cdb-8ceb-70c284b8e2dd, and the wording in QA 6395a109 7.0040 (its answer stays open; the stale "7.0060, open" in its 7.0020 answer is corrected too).
- [x] Task 140.110: `## Updates` entries in DEC ad34e8d1 (derived-state wording) and DEC 2c4a32c5 (`schema_version` in the core set).
- [x] Task 140.120: GOL 86b457d9-58b0-4c9c-8c53-cf7849a72e75 (`directed`), the UCs 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8, 247fe425-e8d7-4eea-b8aa-1740da4ed943, 98135519-b97e-4df0-8386-45ee5a2fb66d and 7f0637c2-9989-4d06-b1de-7c8a402aa17b with their diagrams, and the VCRs ff131e0d-d6de-4e8b-92a4-9e8a11a30279, 1f3c66a5-8bf0-4ffd-930f-6b4a51cdbc21, 36719e74-8826-423c-9fb8-eb6500ed3188 and 076c5618-38d7-47b4-a2e5-5c419f6479ec.
- [x] Task 140.130: Search the current documents (QA history, `## Notes` and `## Updates` excluded) for `schema_version`, `attachments`, `directed` as an attribute, and derived states called "status"; fix every remaining hit.
- [x] Task 140.140: Comments on issue #27 (filters), #29 (type identity DEC) and #35 (ETag).

#### Phase 150: Final Review

- [x] Task 150.100: Independent read-only review: every decision of QA 0f5ed941 "Decisions in force" and of the answered QA 6395a109 questions is captured in a REQ or DEC; the REQs and DECs are unambiguous, complete and consistent and do not contradict each other or any other current document; nothing open is stated as decided, and nothing is added.
- [x] Task 150.110: Resolve every finding; record the outcome in Updates.

#### Phase 160: Close

- [x] Task 160.100: `just validate`, `just diagrams`; pull request into `dev`; the owner merges.
- [x] Task 160.110: Close-out per SOP d1e54ab7-dd46-4d9f-93cc-34a33b116ff5; close issue #48.

## Progress

### Current Status

**As of 2026-12-31 20:07:09.674+01:00 (final)**: the feature is done (status `done`). The owner merged PR #49 into `dev` as merge commit `f64ba0484` (2026-12-31). The feature meets its acceptance criteria ACC-001 to ACC-003. Nothing is handed over; what stays open by design is tracked elsewhere: QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0040, 7.0050 and 7.0070 to 7.0090 (issue #29), the query operations (issue #27), and, decided at implementation, the envelope field names, the position of the version segment and the memory budget per entity. The historical record lives in the dated Updates entries below.

**As of 2026-12-31**: Plan approved. Phase 110: DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 (line format) and DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 (type identity and versions) are accepted (2026-12-31), and DEC 39d5bf8d has its Updates entry; Phase 110 is done. Phase 120 is done: three new REQs with their VCRs. Phase 130 is done: the existing REQs and their VCRs are amended. Phase 140 is done: the rest of the specification is aligned. Phase 150 is done: the final review's findings are resolved. Status `review`: all acceptance criteria are met; the pull request into `dev` is open and waits for the owner's merge (Task 160.100); after the merge, the close-out (Task 160.110).

### Blockers

- None.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-31 20:07:09.674+01:00 - Closeout: PR #49 merged to dev, status review -> done, issue #48 closed

Verification (SOP d1e54ab7-dd46-4d9f-93cc-34a33b116ff5): PR #49 has state `MERGED` (2026-12-31T19:05:27Z); its merge commit `f64ba048468c5835c0dc10b13afe5c8d7495b766` is an ancestor of `origin/dev`. Classification: closeout, because every task is ticked (Task 160.100 by the merge, Task 160.110 by this record) and no phase is deferred. Plan status `review` -> `done`; QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 `draft` -> `active` -> `done` (the QA state machine has no direct `draft` -> `done`); QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 stays `draft`, because its questions 7.0040, 7.0050 and 7.0070 to 7.0090 stay open (issue #29). Issue #48 is closed after this close-out is merged.

#### 2026-12-31 19:44:04.714+01:00 - Phase 160: pull request

ACC-003 is met (`just validate` and `just diagrams` pass); status `review`; the pull request from `feat-48-node-edge-spec` into `dev` is opened.

#### 2026-12-31 18:28:22.245+01:00 - Phase 150: final review and its findings resolved

An independent read-only review (Task 150.100) traced every decision of QA 0f5ed941 "Decisions in force", question 1.0100 and the answered questions of QA 6395a109 to a REQ or DEC, found no contradiction with an accepted DEC, no stale term in a current document and no unresolved reference, and reported twelve findings (B1 to B12). Resolved (Task 150.110): B1, the dependency rule of `Biz.Dfch.GraphMgr.Model`, in REQ 8500785d and VCR b50dc3a7; B2, B5 and B9 by owner decisions (see Decisions Made), in DEC 3b3bb6f1 and DEC f7335480 (Updates), REQ cbad3818, REQ 74be7451, VCR 4e4ff198 and both QAs; B3, tests for timestamps, reserved names, line rewrite and the ETag, in VCR 8b527b1a and VCR d88bf73d; B4, `files` duplicates on replace, in REQ 90cf375e; B6, full names and namespaces, in VCR 5935cd24 and VCR b50dc3a7; B7, the missing-type step, deferred in VCR 05aaee87; B8 and B12, status trimming and built-in category case, in REQ 87690a56 and VCR 7cc7e93d; B10 and B12, open retention and breaking-change rule and the DEC 9bfe464d citation, in DEC 3b3bb6f1 (Updates); B11, further test steps, in VCR 7cc7e93d and VCR 4035325c. ACC-001 met.

#### 2026-12-31 16:09:04.545+01:00 - Phase 140: the rest aligned

Derived states are no longer called "status" in REQ e3883e45, REQ 6d237d5a, REQ 0acf8b18, VCR 657d0942, RSK 6342b261, UC 0b1ae5ce and UC 7f0637c2 (with their sequence diagrams), and QA 6395a109 7.0040; DEC ad34e8d1 and DEC 2c4a32c5 got `## Updates` entries (Task 140.110). `files` instead of `attachments`, and no `schema_version`, in UC 98135519 (with its sequence diagram) and UC 247fe425; no `directed` in GOL 86b457d9, UC 98135519 and VCR a6559738; "Files by URI" in VCR 36719e74, VCR 076c5618, REQ c555b7c1 and QA 0f5ed941; the stale "7.0060, open" in QA 6395a109 is corrected. The sequence diagrams of UC 0b1ae5ce, UC 7f0637c2 and UC 98135519 are rendered again (SVG and PNG); the generated diagrams are unchanged; `just diagrams` reports no finding. Comments with pointers on issues #27, #29 and #35 (Task 140.140).

Search (Task 140.130) checked and left unchanged: the accepted DECs 0256d6fe, 1aa08a7f, 1b5181b9, 9bfe464d and d44f7a55 speak of "attachments in separate storage providers"; that names the concept of content stored outside the shards, not the attribute, and their bodies stay as of acceptance. References to the superseded REQ 41498f3b ("Node Folder Layout with Attachments"), the QA history, the done TSK 066a53fa, the perf-spike TXTs, and documents that state that `schema_version` or `directed` no longer exist are correct as they are.

#### 2026-12-31 14:51:18.320+01:00 - Phase 130: existing REQs amended

Amended, each with a dated `## Notes` entry, and their VCRs with an `## Updates` entry: REQ 2026f706 (Typed Entity; VCR ff131e0d), REQ 7eeb13d8 (Node; VCR 1f3c66a5), REQ 48bb3b36 retitled "Files by URI" (VCR d4639566 retitled "Verification of Files by URI"), REQ 3d4b0381 (Edge, no `directed`; VCR 05aaee87), REQ cbad3818 (line format; VCR 8b527b1a), REQ 0bdb2cfa (Description only), REQ d20e1a61 (VCR 414c04ff), REQ 82eed120 (VCR a6559738), REQ 74be7451 (VCR 4e4ff198), REQ 8500785d (VCR b50dc3a7). Checked and unchanged: REQ dbf313a2 and VCR 5bd9544e (constraints are checked as stored, which holds for undirected edge types too), REQ c555b7c1 (the shard layout is not affected; its link title "Attachments by URI" is left to the search of Task 140.130), VCR 975c2f85 (it does not name `schema_version`).

#### 2026-12-31 11:43:33.179+01:00 - Phase 120: new REQs

Created REQ 87690a56-57c3-49ca-a1c5-5d344e6bb7f2 "Category, Status and Labels" with VCR 7cc7e93d-d59e-4454-ad80-bf3b656acbda, REQ 90cf375e-6c62-4a48-a4b5-42b09bd97329 "List Changes and Conditional Writes" with VCR d88bf73d-6208-4462-aeb6-344738bda0fd, and REQ c4c66e5e-51d6-4e4e-92d2-9f460ac70185 "Entity Filters" with VCR 4035325c-3049-4ddf-a06c-fa4341a4872a, all `draft`, from QA 0f5ed941 "Decisions in force". The filter REQ also holds the in-memory index and the values-in-use operation (refinement finding G1).

#### 2026-12-31 11:05:30.508+01:00 - Phase 110: DECs drafted

The owner approved the plan (Task 100.100); status `progress`. Created DEC f7335480-5dcf-4d42-86e6-c3ba0f859c21 "Stored Line Format of Nodes and Edges" (Task 110.100) and DEC 3b3bb6f1-a637-4ab6-bc65-17518bc39105 "Type Identity and Versions: Full .NET Name with Versioned Namespaces" (Task 110.110), both `draft`; added the Updates entry to DEC 39d5bf8d (Task 110.120). On this write specmgr 0.41.1 raised the frontmatter schema version of DEC 39d5bf8d from 1.0.0 to 1.1.0; its decision text is unchanged.

#### 2026-12-31 10:23:28.286+01:00 - Plan simplified after the refinement review

A `refine-feature` review found 3 errors, 9 gaps, 4 discrepancies and 7 improvements. The owner asked for a pragmatic plan without ceremony and a final review of completeness and consistency. The plan was rewritten: three requirements and three acceptance criteria; the new REQs come before the amendments (E1); 1.0030 is cited (E2); the filters get a REQ (E3); the in-memory index goes into the filter REQ (G1); undirected traversal, the forgotten documents and the VCRs of amended REQs are tasks (G2 to G4); the type-specific order and the remaining summary lines are in the task texts (G8, G9); question numbers carry their QA (I1); issues #29 and #35 get comments (I5); REQ c555b7c1 and REQ dbf313a2 are checked (I7). The mapping table, the ACC search patterns, the git-order check and the diagram steps (G5, I2 to I4) are dropped as ceremony; the final review covers them.

#### 2026-12-31 09:47:22.204+01:00 - Created

The plan was created after PR #47 was merged, from QA 0f5ed941 question 0.0010 and "Decisions in force (as of 2026-12-31)".

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-31 18:28:22.245+01:00 - Owner decisions on the final review

- B2: the namespace of every user type, JSON or C#, must not start with `Biz.Dfch.GraphMgr` (plain prefix); a violation is an error that stops start-up.
- B5: "written back byte for byte" covers the content of each line; a rewrite of a shard writes LF line endings and sorts the lines by id.
- B9: the name and columns of the labels table in the SQL index are an example, decided at implementation.

#### 2026-12-31 10:23:28.286+01:00 - Owner decisions on the refinement review

- The filters of QA 0f5ed941 4.0010 get their own REQ (refinement finding E3).
- No CHANGELOG entry: this is a design feature, not an implementation feature (G6).
- DEC 39d5bf8d gets an `## Updates` entry that points to the new type-identity DEC (G7).
- The undirected-edge mechanism goes into REQ 3d4b0381, not into the type-identity DEC (D4).
- REQ 48bb3b36 is retitled "Files by URI" (I6); its slug stays.
- The handover TXT 4bc8e055-f857-4eda-a2c6-8cf53e0141fb is deleted: its content is in this plan and in QA 0f5ed941.

#### 2026-12-31 09:47:22.204+01:00 - Single source for the specification work

"Decisions in force" in QA 0f5ed941 is the only source for this feature; the questions are consulted only for details; replaced text is no source. Reason: two independent reviews (2026-12-30, 2026-12-31) found that the history in the questions can be misread as current.

### Related PRs / Commits

- [PR #49](https://github.com/dfch/biz.dfch.GraphMgr/pull/49): feat-48: align the specification with the Node and Edge design (merged 2026-12-31, merge commit `f64ba0484`).
- [PR #47](https://github.com/dfch/biz.dfch.GraphMgr/pull/47): Node and Edge design QA, Model draft, and specmgr 0.41.1 (merged 2026-12-31, merge commit `5b79b5345`).
