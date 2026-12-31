---
classification: null
created: '2026-12-31T09:47:22.204+01:00'
id: feat-48-node-edge-spec
status: planning
type: feat
updated: '2026-12-31T09:57:19.773+01:00'
version: 1.0.0
---

# Feature: Node and Edge: Align the Specification with QA 0f5ed941

## Plan

### Overview

QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 ("GraphMgr Node and Edge Design — Elicitation Q&A", merged in [PR #47](https://github.com/dfch/biz.dfch.GraphMgr/pull/47)) decided the design of the built-in Node and Edge entities: the core attributes, category, status and labels, the ETag, the line format, edge shapes and undirected edge types, the filters, and the type string. Its section "Decisions in force (as of 2026-12-31)" lists every decision in one line; its question 0.0010 lists the documents that must change. QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 answered type identity and versions (7.0010 to 7.0030, 7.0060).

This feature turns those decisions into the binding specification: two new DECs, amendments of the core REQs, two new REQs, and the alignment of the remaining REQs, DECs, UCs, VCRs and diagrams. The C# draft in `src/Biz.Dfch.GraphMgr.Model` already follows the decisions and is not changed here. Tracking issue: [#48](https://github.com/dfch/biz.dfch.GraphMgr/issues/48).

### Requirements

- REQ-001: Every line of "Decisions in force" (QA 0f5ed941, More Information) lands in at least one binding document (REQ or DEC) that names its source question; no binding document states as decided what the QA marks as open (the position of the version segment, the memory budget per entity) or adds a decision the QA does not contain.
- REQ-002: specmgr documents are changed only with the specmgr MCP tools; every changed or new document passes `specmgr lint` and `just validate`. Superseded documents and `docs/history/` are not changed.
- REQ-003: The body of an accepted DEC stays as of acceptance; a change to an accepted DEC is an `## Updates` entry (convention of FEAT feat-22-spec-followup).
- REQ-004: The two new DECs (line format; type identity and versions) are created as drafts and accepted by the owner before the REQs that cite them are finished.
- REQ-005: Every changed REQ records the change in its `## Notes` with the date, the reason and the source question of QA 0f5ed941; a new REQ gets a VCR that states how it is verified.
- REQ-006: Every document named in QA 0f5ed941 question 0.0010 (including the additions after the reviews of 2026-12-30 and 2026-12-31 and for 1.0100) is changed, or accepted unchanged with a reason recorded in this plan.
- REQ-007: When a UC changes, its diagrams and renders are regenerated in the same commit (`AGENTS.md`, "diagrams/").
- REQ-008: Before the pull request, an independent read-only review checks every changed and new document against "Decisions in force"; every finding is fixed or answered with a reason in this plan.

### Acceptance Criteria

- [ ] ACC-001: A table in this plan's More Information maps every line of "Decisions in force" to the documents that carry it; no line is unmapped, and the open points are named as open in the documents. The review of Phase 150 confirms that no binding document contains a decision outside "Decisions in force" (REQ-001).
- [ ] ACC-002: `just validate` passes, and a search of the current documents (excluding superseded documents, `docs/history/`, `## Notes`, `## Updates` and QA history) finds no `schema_version`, no `attachments` as an attribute name, no `directed` attribute, and no derived state called "status". `git diff dev` shows no change to a superseded document or to `docs/history/`, and every changed specmgr document has a later `updated` value in its frontmatter than on `dev` (REQ-002, REQ-006).
- [ ] ACC-003: The accepted DECs ad34e8d1 and 2c4a32c5 differ from `dev` only in `updated` and `## Updates` (REQ-003).
- [ ] ACC-004: The two new DECs have the status `accepted`, and their acceptance is earlier than the commits of Phases 120 and 130 that finish the REQs citing them (REQ-004).
- [ ] ACC-005: Every changed REQ has a dated `## Notes` entry; each new REQ has a VCR (REQ-005).
- [ ] ACC-006: Every document of QA 0.0010 is ticked in the Task List or listed with its reason in Decisions Made (REQ-006).
- [ ] ACC-007: `just diagrams` passes, and every changed UC has regenerated diagrams and renders (REQ-007).
- [ ] ACC-008: The review report is summarised in Updates, and every finding is resolved (REQ-008).

### Scope

#### Included

- The two new DECs, the REQ amendments and the two new REQs with their VCRs.
- Rewording and alignment of the REQs, DECs (through `## Updates`), UCs, VCRs and diagrams named in QA 0f5ed941 question 0.0010.
- The wording of QA 6395a109 question 7.0040 (derived states).
- A comment on [issue #27](https://github.com/dfch/biz.dfch.GraphMgr/issues/27) with the filters of QA 0f5ed941 question 4.0010.

#### Explicitly Out Of Scope

- New design decisions; a gap found while writing goes back to the owner as a question and is recorded in Decisions Made.
- The core library implementation (serialiser options, configuration, type registry) and changes to the C# draft.
- The open questions of QA 6395a109 (7.0040, 7.0050, 7.0070 to 7.0090; [issue #29](https://github.com/dfch/biz.dfch.GraphMgr/issues/29)) and the search design ([issue #26](https://github.com/dfch/biz.dfch.GraphMgr/issues/26)).
- Superseded documents and `docs/history/`.

### Dependencies

#### Depends On

- PR #47 (merged 2026-12-31): QA 0f5ed941, the answers in QA 6395a109, the C# draft, specmgr 0.41.1.

#### Blocks

- None.

### Design Notes

Order of work: the DECs first (Phase 110), because the REQs cite them; then the core REQs (Phase 120) and the new REQs (Phase 130); then the rewording and alignment (Phase 140), which only follows what the earlier phases fixed; then the review (Phase 150).

Source rule: "Decisions in force" is the only source. The questions hold the history; text marked "[Replaced ...]" is not a source. When a document needs a detail that the summary does not state, the question is checked; if the question does not decide it either, it goes back to the owner.

Conventions carried over from FEAT feat-22-spec-followup: accepted DECs keep their body and get `## Updates` entries; a REQ change is recorded in the REQ's `## Notes`; REQ `## Level` is `SRS`; full UUIDs in new cross-references.

### Related Decisions

- DEC 39d5bf8d-8be2-4cd9-8f9b-4c463225b28d: Type Definitions: JSON Schema or C# Class per Type, Never Both
- DEC 0256d6fe-e130-4d77-a48c-2201ef13b856: Storage Layout: Sharded JSONL with 3-Character Id-Prefix Shards
- DEC ad34e8d1-ba76-4176-affc-31f843d94961: Write Concurrency: Single Writer
- DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b: Overall Approach: Bespoke System Following the specmgr Pattern
- DEC d44f7a55-6234-47ba-b0b8-a7fcae1b06b9: In-Memory Model and Cold Start

### Task List

#### Phase 100: Plan Review

- [ ] Task 100.100: The owner reviews this plan (optionally after a `refine-feature` run) and approves it; corrections are made before Phase 110.

#### Phase 110: New DECs

- [ ] Task 110.100: Create the DEC on the line format (flat; camelCase keys; pinned core order; default values omitted, `null` rejected; reserved names, compared without case, frozen at the first release; timestamps in UTC with three millisecond digits and `Z`; ETag XXH3 over the stored line, never stored; no `schema_version`, no `directed`; hand-edited lines per 5.0010), status `draft`.
- [ ] Task 110.110: Create the DEC on type identity and versions (type string = full .NET name; user types in their own namespace; rename = new type; versioned namespace `V<major>_<minor>_<patch>`, the segment position named as open; unversioned types; JSON type namespace and version in the envelope; undirected edge types through `IUndirectedEdge` or an envelope flag), status `draft`.
- [ ] Task 110.120: The owner accepts both DECs (`set_status` to `accepted`).

#### Phase 120: Core REQ Amendments

- [ ] Task 120.100: Amend REQ 2026f706-e8cd-42c7-be67-db7746c16374 (Typed Entity): core set without `schema_version`; `description` required with default `""`; `name` rules; category, status and labels by reference to the new REQ; timestamps; ETag; the 4 096 code-point limit.
- [ ] Task 120.110: Amend REQ 7eeb13d8-c1bd-45b8-8b24-bca94c2998f9 (Node) and REQ 48bb3b36-18a3-44b9-808d-057d9da561e6 (Attachments by URI): `files`, zero or more absolute URIs, no duplicates, order kept.
- [ ] Task 120.120: Amend REQ 3d4b0381-c825-474b-acaf-3ada75a0ee56 (Edge): no `directed` attribute; undirected edge types; self-loops, parallel edges and the rules of 1.0070; align VCR 05aaee87-40b0-4d7e-b572-67337dbd2aaf.
- [ ] Task 120.130: Amend REQ cbad3818-4c88-47ae-ba5b-2f5ae9125e86 (Deterministic Plain-Text Storage): order and omitted defaults by reference to the line-format DEC; align VCR 8b527b1a-6819-4074-b766-0facd8421c66.
- [ ] Task 120.140: Amend REQ 0bdb2cfa-6c79-41e7-988e-c973a2124cc8 (Id Allocation): drop `schema_version` from the ignored caller values.
- [ ] Task 120.150: Amend REQ d20e1a61-7dad-4978-812b-53f35287acf4 (Per-Line Failure Isolation): non-canonical lines accepted, unknown top-level properties invalid, `"category":""` invalid, the derived state `readOnly`.

#### Phase 130: New REQs

- [ ] Task 130.100: Create the REQ on category, status and labels (1.0020, 1.0040, 1.0050, 1.0090) and its VCR.
- [ ] Task 130.110: Create the REQ on list changes and conditional writes (1.0060, 1.0010 ETag, 5.0010 no-op writes) and its VCR.

#### Phase 140: Rewording and Alignment

- [ ] Task 140.100: Derived states named `dangling`, `readOnly`, `missingType`, never "status": REQ e3883e45-2df2-46c0-8a18-1178f86c3ae6, REQ 74be7451-2b4a-4173-827f-098ccf795fe4, REQ 6d237d5a-0bab-4bce-b331-51d4a2c008c2, REQ 0acf8b18-5a02-4a84-a210-c5f634f91fc7, and QA 6395a109 question 7.0040.
- [ ] Task 140.110: `## Updates` entries in DEC ad34e8d1-ba76-4176-affc-31f843d94961 (derived-state wording) and DEC 2c4a32c5-c9a7-4ad7-8740-53288b3ff15b (`schema_version` in the core set).
- [ ] Task 140.120: Amend REQ 8500785d-3cc5-4e9b-ba0b-f4fd43f4d8ff (C# Types): the allow-list names `Biz.Dfch.GraphMgr.Model` as the type API.
- [ ] Task 140.130: Amend REQ 82eed120-84d0-4ae9-b9c3-f0bf4f6d05fa (traversal filters beyond type) and REQ 74be7451-2b4a-4173-827f-098ccf795fe4 (labels table) for QA 4.0010.
- [ ] Task 140.140: Align UC 0b1ae5ce-bc8e-4e11-beb8-3b75455dfec8, UC 247fe425-e8d7-4eea-b8aa-1740da4ed943, UC 98135519-b97e-4df0-8386-45ee5a2fb66d and UC 7f0637c2-9989-4d06-b1de-7c8a402aa17b; regenerate their diagrams and renders.
- [ ] Task 140.150: Align VCR ff131e0d-d6de-4e8b-92a4-9e8a11a30279, VCR 1f3c66a5-8bf0-4ffd-930f-6b4a51cdbc21, VCR d4639566-8f57-4722-bfbc-7a59d010a9e2, VCR 36719e74-8826-423c-9fb8-eb6500ed3188 and VCR 076c5618-38d7-47b4-a2e5-5c419f6479ec.
- [ ] Task 140.160: Sweep the current documents for `schema_version`, `attachments`, `directed` and derived states called "status"; fix or record each remaining hit (ACC-002).
- [ ] Task 140.170: Comment on issue #27 with the filters of QA 4.0010.

#### Phase 150: Review

- [ ] Task 150.100: Independent read-only review of every changed and new document against "Decisions in force" and the mapping table of ACC-001.
- [ ] Task 150.110: Resolve every finding; record the outcome in Updates.

#### Phase 160: Close

- [ ] Task 160.100: Run the gates (`just validate`, `just diagrams`, `just reuse-lint`, `just commit-check`); open the pull request into `dev`; the owner merges.
- [ ] Task 160.110: After the merge, the close-out per SOP d1e54ab7-dd46-4d9f-93cc-34a33b116ff5; close issue #48.

## Progress

### Current Status

**As of 2026-12-31**: Plan drafted on branch `feat-48-node-edge-spec`; waiting for the owner's review (Task 100.100). No document has been changed yet.

### Blockers

- None.

### Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-31 09:47:22.204+01:00 - Created

The plan was created after PR #47 was merged, from QA 0f5ed941 question 0.0010 and "Decisions in force (as of 2026-12-31)".

### Decisions Made

<!-- Newest entry first -- prepend new entries directly below this comment. -->

#### 2026-12-31 09:47:22.204+01:00 - Single source for the specification work

"Decisions in force" in QA 0f5ed941 is the only source for this feature; the questions are consulted only for details; replaced text is no source. Reason: two independent reviews (2026-12-30, 2026-12-31) found that the history in the questions can be misread as current.

### Related PRs / Commits

- [PR #47](https://github.com/dfch/biz.dfch.GraphMgr/pull/47): Node and Edge design QA, Model draft, and specmgr 0.41.1 (merged 2026-12-31, merge commit `5b79b5345`).

### More Information

The mapping table of ACC-001 is added here during Phases 110 to 140.
