---
classification: null
created: '2026-12-30T07:20:29.642+01:00'
id: 4bc8e055-f857-4eda-a2c6-8cf53e0141fb
status: draft
type: txt
updated: '2026-12-31T08:57:35.890+01:00'
version: 1.0.0
---

# Handover: Node and Edge Design, Model Draft and specmgr 0.41.1 (2026-12-30)

This note hands the work of the session of 2026-12-28 to 2026-12-30 over to the next agent. The session ended because the host had to be stopped. Read `AGENTS.md` first; it holds the rules (no direct push to `dev`, merge commits only, specmgr documents only through the MCP tools, `CHANGELOG.md` rules).

## 1. State of the repository

- Branch `docs-qa-node-edge-design`, created from `dev` at `734065b67`. Five commits plus the commit of this note; **nothing is pushed, there is no pull request**.
  1. `771997f95` docs(qa): the Node and Edge design QA 0f5ed941-4c05-498d-9330-e72c7e2f6194 and the answers to QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517 7.0020/7.0030.
  2. `7ee8b01b4` feat(model): new projects `src/Biz.Dfch.GraphMgr.Model` and `tests/Biz.Dfch.GraphMgr.Model.Tests`, architecture rule `ModelMustNotDependOnOtherGraphMgrAssemblies`, CHANGELOG entry.
  3. `e05f08e3d` docs(qa): review follow-up answers, replaced passages marked `[Replaced ...]`, "Decisions in force" summary, extended outcome list.
  4. `5da8bde69` fix(model): draft aligned with the follow-up decisions (46 tests).
  5. `514c7f097` build(deps): `SPECMGR_VERSION=0.41.1`; QA frontmatter version 2.0.0, UC 2.1.0.
- All gates passed at the last commit: `just build`, `just test-unit`, `just test-architecture`, `just format-dotnet`, `just validate`, `just reuse-lint`, `just check-pins`, `just diagrams`, `just commit-check dev..HEAD`.
- Never commit `ses_5cc018ad-eaab-4dcb-82ef-dbc5182923d3-do-not-commit-or-push-me.md` in the repository root (local transcript).

## 2. Where the decisions are

- **Source of truth:** QA 0f5ed941-4c05-498d-9330-e72c7e2f6194, section More Information, "Decisions in force (2026-12-30)": one line per decision. Every question of the QA is answered (no `TODO`). Earlier answers that were replaced are kept as history and marked `[Replaced ...]`; do not take them as current.
- QA 6395a109-4b6d-40b9-aa65-7bc7c5d25517: 7.0010 (type string is the full .NET name), 7.0020 (versioned namespace `V<major>_<minor>_<patch>`, unversioned types allowed) and 7.0030 (`schema_version` dropped) are answered; 7.0040 to 7.0090 are still open (GitHub issue #29).
- The C# draft in `src/Biz.Dfch.GraphMgr.Model` implements the decisions; parts that rest on a recommendation only are marked `DRAFT` in the XML documentation.

## 3. Next steps

1. Write the REQ and DEC work listed in QA 0f5ed941, question 0.0010 ("Output to write next" and "Added after the review of 2026-12-30"), with the specmgr MCP tools, using "Decisions in force" as the only source:
   - amend REQ 2026f706, REQ 7eeb13d8, REQ 48bb3b36, REQ 3d4b0381, REQ cbad3818 (and VCR 8b527b1a), REQ 0bdb2cfa, REQ 8500785d, REQ 82eed120, REQ 74be7451, REQ d20e1a61;
   - reword the derived states ("dangling status", "read-only status" become `dangling`, `readOnly`, `missingType`) in REQ e3883e45, REQ 74be7451, REQ d20e1a61, REQ 6d237d5a, REQ 0acf8b18 and, through an Updates entry, DEC ad34e8d1 (accepted);
   - new REQ for category, status and labels; new REQ for list changes and conditional writes (ETag);
   - new DEC for the line format; new DEC for type identity and versions (issue #29);
   - align UC 0b1ae5ce, UC 247fe425, UC 98135519 and VCR ff131e0d, VCR 1f3c66a5, VCR d4639566, VCR 36719e74 (`schema_version`, `attachments`); regenerate UC diagrams if a UC changes (`AGENTS.md`, diagrams).
   - feed the filters of QA 4.0010 into GitHub issue #27.
2. Then run an independent read-only review of the new and changed REQs and DECs against "Decisions in force" (every decision lands once, nothing undecided is added, the C# draft matches). The first review (2026-12-30) was done with a general-purpose agent given only the documents and a checklist.
3. Ask the owner before pushing and before opening the pull request into `dev`. The owner asked to commit but not to push.

## 4. Known issues of the environment

- **.NET crashes:** `dotnet build` and `dotnet format` sometimes abort with `Internal CLR error (0x80131506)` (exit code 134). Cause: the Ubuntu package `dotnet10` (runtime 10.0.16, linked to the system `libunwind` 1.8.3), not this code. A rerun passes. GitHub issue #46 tracks the switch to Microsoft's SDK build; `~/.dotnet` holds a Microsoft SDK 10.0.405 that does not match `global.json` (10.0.116). CI uses `actions/setup-dotnet` and is not affected. Do not run `dotnet build-server shutdown`: the build servers are shared with other sessions of the user.
- **specmgr version:** the global MCP configuration starts specmgr without a version, so it takes the newest release. It now matches the pin (0.41.1). If a newer specmgr appears and documents written through the MCP server fail `just validate`, raise `SPECMGR_VERSION` (only in `tools/versions.env`) and migrate the frontmatter `version` lines; on 2026-12-30 that was the whole migration.
- **Telemetry:** `DOTNET_CLI_TELEMETRY_OPTOUT=1` and `TESTINGPLATFORM_TELEMETRY_OPTOUT=1` are set for the user (`~/.profile`, `~/.bashrc`, `~/.config/environment.d/60-dotnet-telemetry-optout.conf`); MOTD news is off. In the repository `biz.dfch.LlmOps`, TXT bceba89c-c19a-4def-95df-168e90cc519c ("Data Leakage") lists what else to switch off; it is not committed there, and `apt_news` is still on (`sudo pro config set apt_news=false`).

## Updates

<!-- Newest entry first -- prepend new entries directly below this comment. -->

### 2026-12-31 08:57:22.939+01:00 - Second review done

The branch was pushed on 2026-12-30. A second independent review (2026-12-31) verified the cleanup of QA 0f5ed941 and found the summary not yet safe as the only source. The owner then decided six further points (status trimming, length and declared-list rules; the namespace of JSON types from a required envelope field, QA 6395a109 7.0060; no limit on the number of labels; `files` add and remove details; case-insensitive status filters; a write that changes no value does not rewrite the line). Both QAs were corrected, "Decisions in force (as of 2026-12-31)" was rewritten, the 0.0010 list was extended (UC 7f0637c2, UC 0b1ae5ce, REQ 74be7451, VCR 076c5618, DEC 2c4a32c5), and the tests use full .NET type names. Next step unchanged: open the pull request after the owner's approval, then the REQ and DEC work of 0.0010.

### 2026-12-30 07:20:29.642+01:00 - Created

Created at the end of the session, before the host was stopped.
